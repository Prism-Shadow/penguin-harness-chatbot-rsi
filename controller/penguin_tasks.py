"""PenguinHarness task dispatch for the external controller; no access to hidden scoring."""
import sys
import time
from urllib.request import Request

from workflow import ROOT, save
sys.path.insert(0,str(ROOT/"penguin"))
from configure import Client

ROLES = {"dialogue_state", "answer_routing"}
DEFAULT_TASK_STALL_SECONDS = 300
DEFAULT_TASK_HARD_SECONDS = 900


class Dispatch:
    def __init__(self, server, token_file, project, ledger, task_stall_seconds, task_hard_seconds, requests):
        self.api=Client(server,token_file)
        self.project=project
        self.ledger=ledger
        self.task_stall_seconds=task_stall_seconds
        self.task_hard_seconds=task_hard_seconds
        self.request_cap=requests
        self.used=0
        self.routes=[]
        self.records=[]
        self.progress=None
        self.flush("ready")

    def flush(self, state, pending=None, *, stop_reason=None):
        save(self.ledger,{"state":state,"pending":pending,"used":self.used,"cap":self.request_cap,
                          "tasks":self.records,"sessions":self.routes,"progress":self.progress,
                          "stop_reason":stop_reason})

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
        if type(turns) is not int or not 1<=turns<=8:
            self.flush("halted_before_dispatch",stop_reason="invalid_turn_limit")
            raise RuntimeError("Optimizer task request limit must be between 1 and 8")
        if turns>min(remaining_phase_requests,self.request_cap-self.used):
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
        self.flush("dispatch",{"session":route,"reserved":turns})
        started=time.monotonic()
        last_progress=started
        event_count=0
        request_count=0
        outcome="task_end"
        try:
            self.api.call("POST",route+"/tasks",{"input":[{"type":"text","text":prompt}]})
            while True:
                events=self.events(route)
                now=time.monotonic()
                if len(events)>event_count:
                    event_count=len(events)
                    last_progress=now
                request_count=max(request_count,sum(e.get("type")=="request_begin" for e in events))
                idle=self.state(route)["status"]=="idle"
                if request_count>turns:
                    outcome="request_overrun"
                    break
                if idle and any(e.get("type")=="task_end" for e in events):
                    break
                if now-started>=self.task_hard_seconds:
                    outcome="task_time_limit"
                    break
                if now-last_progress>=self.task_stall_seconds:
                    outcome="task_stalled"
                    break
                time.sleep(.4)
        except (Exception,SystemExit):
            outcome="dispatch_error"
            raise
        finally:
            stop_error=None
            certainty=True
            try:
                if self.state(route)["status"]!="idle":
                    self.abort(route)
            except (Exception,SystemExit) as error:
                stop_error=error
                outcome="abort_failed"
                certainty=False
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
            halted=stop_error is not None or outcome in {"request_overrun","dispatch_error"}
            self.flush("halted_after_dispatch" if halted else "idle",
                       {"session":route,"reserved":turns} if stop_error is not None else None,
                       stop_reason=outcome if halted else None)
            if stop_error is not None:
                raise RuntimeError("Dispatch halted. Verify recorded session idle before any evaluation.") from stop_error
        if outcome=="request_overrun":
            raise RuntimeError("PenguinHarness exceeded a request reservation; the controller has stopped")
        return self.records[-1]
