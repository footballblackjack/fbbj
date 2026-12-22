from update import rank, status

def test_status():
    assert status([9, 6, 5, 1]) == "won"
    assert status([9, 7, 5, 0]) == "stuck"   # 21 but one player has no goal
    assert status([9, 7, 4, 0]) == "in"      # 20, and the blank player can score the 21st
    assert status([10, 10, 0, 0]) == "stuck" # 20 with two still to score
    assert status([9, 7, 5, 1]) == "bust"
    assert status([22, 0, 0, 0]) == "bust"
    assert status([0, 0, 0, 0]) == "in"

def test_rank():
    def e(n, g): return {"name": n, "total": sum(g), "blanks": g.count(0), "status": status(g)}
    r = rank([e("bust", [9,9,9,1]), e("b", [5,5,1,1]), e("a", [5,5,1,1]), e("won", [9,6,5,1]), e("low", [1,0,0,0])])
    assert [(x["name"], x["rank"]) for x in r] == [("won",1),("a",2),("b",2),("low",4),("bust",5)]

if __name__ == "__main__":
    test_status(); test_rank(); print("ok")
