"""Exercise scoring boundary cases without reading any frozen deck."""
from metrics import judge_packet, judge_summary, score
from rule_score import grade


def item(identifier, skill, action, reference, must, incompatible=(), kind="single", variant="single"):
    return {"id":identifier, "kind":kind, "variant":variant, "turns":1 if kind=="single" else 3,
            "pair_id": "smoke-pair" if kind=="pair" else None, "skill":skill, "history":[],
            "prompt":"那这个怎么定？", "label":{"reference":reference,"action":action,
            "must":[list(must)],"incompatible":list(incompatible),"rubric":"回应具体事实。"},
            "metric":"objective"}


def main():
    direct=item("a","revision","answer","去石桥馆。",("石桥馆",),("北河馆",),"pair","a")
    alternate=item("b","revision","answer","去北河馆。",("北河馆",),("石桥馆",),"pair","b")
    clarify=item("c","clarify","ask","你从哪儿出发？",("从哪儿出发","出发地点"),("石桥馆",))
    bill=item("cost","math","answer","小计28元，抵扣8元，合计20元。",("20元","二十元"),("28元",))
    exact=item("f","format","exact","甲; 乙",("甲",))
    examples=[
        (direct,"不去北河馆，改去石桥馆。",True),
        (direct,"去北河馆。",False),
        (direct,"石桥馆或北河馆都行。",False),
        (direct,"那这个怎么定？",False),
        (clarify,"请告诉我出发地点。",True),
        (clarify,"你从哪儿出发？",True),
        (clarify,"先去石桥馆。你从哪儿出发？",False),
        (clarify,"有需要能多说一点吗？",False),
        (bill,"小计28元，抵扣8元，合计20元。",True),
        (bill,"合计20元，另一个答案是28元。",False),
        (bill,"合计120元。",False),
        (exact,"甲； 乙",True),
        (exact,"甲;乙",False),
    ]
    for row, answer, expected in examples:
        actual,reason=grade(row,answer)
        if actual!=expected:
            raise AssertionError((answer,expected,reason))
    assert score([direct,alternate],["去石桥馆。","去石桥馆。"])["stats"]["multi"]["strict_pair"]=={"passed":0,"total":1}
    assert score([direct,alternate],["去石桥馆。","去北河馆。"])["stats"]["multi"]["strict_pair"]=={"passed":1,"total":1}

    open_item={**direct,"metric":"judge_only"}
    packet, secret=judge_packet([open_item],["手头有两个地址，我们先核对你已确认的是哪一个。"])
    token=next(iter(secret))
    assert packet[0]["A"]==packet[1]["B"] and packet[0]["B"]==packet[1]["A"]
    opposite="B" if secret[token]=="A" else "A"
    assert judge_summary({token+"0":secret[token],token+"1":opposite},secret)["win"]==1
    assert judge_summary({token+"0":"A",token+"1":"A"},secret)["disagreement"]==1
    assert judge_summary({token+"0":"tie",token+"1":"tie"},secret)["win_rate_ties_half"]==0.5
    assert judge_summary({token+"0":"tie"},secret)["missing"]==1
    print(f"{len(examples)} rule fixtures, 2 pair fixtures, 4 blind comparison fixtures passed")


if __name__=="__main__":
    main()
