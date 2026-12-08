"""PenguinHarness task dispatch for the external controller; no access to hidden scoring."""
import json
from pathlib import Path
import sys
import time
from urllib.request import Request

from workflow import ROOT, save
sys.path.insert(0,str(ROOT/"penguin"))
from configure import Client

ROLES = {"dialogue_state", "answer_routing"}


class Dispatch:
    def __init__(self, server, token_file, project, ledger, seconds, requests):
        self.api=Client(server,token_file)
        self.project=project
        self.ledger=ledger
        self.deadline=time.monotonic()+seconds
        self.request_cap=requests
        self.used=0
        self.routes=[]
        self.records=[]
        self.flush("ready")

    def flush(self, state, pending=None):
        save(self.ledger,{"state":state,"pending":pending,"used":self.used,"cap":self.request_cap,
                          "tasks":self.records,"sessions":self.routes})

    def state(self, route):
        return self.api.call("GET",route)["session"]

    def events(self, route):
        return [item["payload"] for item in self.api.call("GET",route+"/messages")["messages"] if item.get("payload")]

    def abort(self, route):
        req=Request(self.api.address+route+"/abort",method="POST",data=b"{}",
                    headers={"Authorization":"Bearer "+self.api.token,"Content-Type":"application/json"})
        with self.api.http.open(req,timeout=10) as response:
            if response.status!=202:
                raise RuntimeError("PenguinHarness did not accept the abort")
        until=time.monotonic()+20
        while time.monotonic()<until:
            if self.state(route)["status"]=="idle":
                return
            time.sleep(.4)
        raise RuntimeError("PenguinHarness did not return to idle")

    def all_idle(self):
        return all(self.state(route)["status"]=="idle" for route in self.routes)

    def verify_masks(self, roots):
        plugins=self.api.call("GET","/api/admin/plugin-config")["plugins"]
        sandbox=next(item for item in plugins if item["name"]=="sandbox")
        values=sandbox["values"]
        if not (sandbox["backend"]["installed"] and values["enabled"]):
            raise RuntimeError("PenguinHarness sandbox is unavailable")
        for path in roots:
            if not any(path==mask or path.startswith(mask.rstrip("/")+"/") for mask in values["maskPaths"]):
                raise RuntimeError(f"Missing required sandbox mask: {path}")

    def run(self, role, workspace, prompt, remaining_phase_requests):
        if role not in ROLES:
            raise ValueError("unexpected developer role")
        path=f"/api/projects/{self.project}/agents/{role}"
        turns=self.api.call("GET",path+"/config")["config"]["maxTurns"]
        if (not isinstance(turns,int) or not 1<=turns<=8
                or turns>min(remaining_phase_requests,self.request_cap-self.used)
                or time.monotonic()>=self.deadline):
            return None
        route="/api/sessions/"+self.api.call("POST",path+"/sessions",{
            "provider":"penguin-go","modelId":"deepseek-flash","workspace":str(workspace),"client":"cli",
            "approvalMode":"allow-all","sandbox":{"mode":"workspace-write","network":"none"},
        })["session"]["sessionId"]
        self.routes.append(route)
        self.flush("session_created",{"session":route,"reserved":turns})
        sandbox=self.state(route)["sandbox"]
        if (sandbox["mode"],sandbox["network"])!=("workspace-write","none") or not (
            "penguin-bwrap" in sandbox.get("backendsInUse",[]) and sandbox.get("confinementSupported")
            and sandbox.get("noNetworkSupported") and sandbox.get("masksPaths")
        ):
            raise RuntimeError("Optimizer session lacks configured isolation")
        if time.monotonic()>=self.deadline:
            self.flush("deadline")
            return None
        self.flush("dispatch",{"session":route,"reserved":turns})
        started=time.monotonic()
        request_count=0
        outcome="task_end"
        try:
            self.api.call("POST",route+"/tasks",{"input":[{"type":"text","text":prompt}]})
            while True:
                events=self.events(route)
                request_count=sum(e.get("type")=="request_begin" for e in events)
                idle=self.state(route)["status"]=="idle"
                if request_count>turns:
                    outcome="request_overrun"
                    break
                if time.monotonic()>=self.deadline:
                    outcome="deadline"
                    break
                if idle and any(e.get("type")=="task_end" for e in events):
                    break
                time.sleep(.4)
        finally:
            stop_error=None
            certainty=True
            try:
                if self.state(route)["status"]!="idle":
                    self.abort(route)
            except (Exception,SystemExit) as error:
                stop_error=error
                outcome="abort_failed"
            try:
                request_count=max(request_count,sum(e.get("type")=="request_begin" for e in self.events(route)))
            except (Exception,SystemExit) as error:
                stop_error=stop_error or error
                certainty=False
                if outcome!="abort_failed":
                    outcome="event_read_failed"
            self.used+=request_count
            if request_count>turns and stop_error is None:
                outcome="request_overrun"
            self.records.append({"session":route,"agent":role,"reserved":turns,"requests":request_count,
                                 "request_count_complete":certainty,
                                 "seconds":round(time.monotonic()-started,2),"result":outcome})
            self.flush("idle" if stop_error is None else "halted_after_dispatch",
                       None if stop_error is None else {"session":route,"reserved":turns})
            if stop_error is not None:
                raise RuntimeError("Dispatch halted. Verify recorded session idle before any evaluation.") from stop_error
        if outcome=="request_overrun":
            raise RuntimeError("PenguinHarness exceeded a request reservation; the controller has stopped")
        return self.records[-1]
