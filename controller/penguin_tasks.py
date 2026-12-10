"""PenguinHarness task dispatch for the external controller; no access to hidden scoring."""
from concurrent.futures import ThreadPoolExecutor
import sys
import time
from urllib.request import Request
from urllib.parse import urlencode

from workflow import ROOT, save
from roster import LANES, MAX_TASK_REQUESTS
sys.path.insert(0,str(ROOT/"penguin"))
from configure import Client

ROLES = LANES.keys()
DEFAULT_TASK_STALL_SECONDS = 300
DEFAULT_TASK_HARD_SECONDS = 900


def _count_requests(events):
    raw = sum(e.get("type") == "request_begin" for e in events)
    retries = sum(
        e.get("type") == "turn_retried"
        or (e.get("type") == "request_end" and e.get("status") == "retryable")
        for e in events
    )
    return max(0, raw - retries)


class Dispatch:
    def __init__(self, server, token_file, project, ledger, task_stall_seconds, task_hard_seconds, requests):
        self.api=Client(server,token_file)
        self.server=server
        self.token_file=token_file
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

    def recover_routes(self, ledger):
        routes=set(ledger["sessions"])
        if ledger["state"]=="creating_session":
            pending=ledger["pending"]
            base=f'/api/projects/{pending["project"]}/agents/{pending["agent"]}/sessions'
            query=urlencode({"workspaceGroup":pending["workspace"]})
            sessions=self.api.call("GET",base+"?"+query)["sessions"]
            routes.update("/api/sessions/"+row["sessionId"] for row in sessions
                          if row.get("workspace")==pending["workspace"])
        return routes

    def child(self, ledger):
        return Dispatch(self.server, self.token_file, self.project, ledger, self.task_stall_seconds,
                        self.task_hard_seconds, MAX_TASK_REQUESTS)

    def wave(self, jobs):
        jobs=list(jobs)
        reserve=len(jobs)*MAX_TASK_REQUESTS
        if not jobs or reserve>self.request_cap-self.used:
            raise ValueError("wave exceeds the available request reservation")
        directory=self.ledger.parent/"wave-ledgers"
        directory.mkdir(exist_ok=True)
        children=[self.child(directory/f"{job.index:02}.json") for job in jobs]
        self.flush("dispatch_wave",{"reserved":reserve})
        failed=True
        try:
            with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
                futures=[pool.submit(child.run,job.role,job.workspace,job.message,MAX_TASK_REQUESTS)
                         for child,job in zip(children,jobs,strict=True)]
                results=[f.result() for f in futures]
            if any(result is None for result in results):
                raise RuntimeError("wave could not spend its reserved requests")
            if not all(child.all_idle() for child in children):
                raise RuntimeError("wave sessions are not confirmed idle")
            failed=False
            return results
        finally:
            for child in children:
                self.used+=child.used
                self.records.extend(child.records)
                self.routes.extend(child.routes)
            self.flush("halted_wave" if failed else "idle",
                       stop_reason="wave_dispatch_failed" if failed else None)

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
        lane=LANES[role]
        if type(turns) is not int or turns!=lane["max_turns"] or not 1<=turns<=MAX_TASK_REQUESTS:
            self.flush("halted_before_dispatch",stop_reason="invalid_turn_limit")
            raise RuntimeError("Optimizer task request limit differs from the frozen roster")
        if turns>min(remaining_phase_requests,self.request_cap-self.used):
            return None
        self.flush("creating_session",{"reserved":turns,"workspace":str(workspace),
                                       "agent":role,"project":self.project})
        route="/api/sessions/"+self.api.call("POST",path+"/sessions",{
            "provider":lane["provider"],"modelId":lane["model_id"],"workspace":str(workspace),"client":"cli",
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
                request_count=max(request_count,_count_requests(events))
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
                request_count=max(request_count,_count_requests(self.events(route)))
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
