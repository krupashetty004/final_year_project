from verify_public_shelf import iou, metrics, summarize
import pytest


def test_perfect_detection():
    t=[[[0,0,10,10]]]
    assert summarize(t,[[([0,0,10,10],.9)]])["mean_ap101_50_95"] == 1


def test_duplicate_is_false_positive():
    t=[[[0,0,10,10]]]
    r=metrics(t,[[([0,0,10,10],.9),([0,0,10,10],.8)]])
    assert (r["tp"],r["fp"],r["fn"])==(1,1,0)


def test_confidence_order_and_count_error():
    t=[[[0,0,10,10],[20,20,30,30]]]
    r=summarize(t,[[([50,50,60,60],.9),([0,0,10,10],.8)]])
    assert (r["tp"],r["fp"],r["fn"])==(1,1,1)
    assert r["visible_count_mae"]==0
    assert 0<r["ap101"]<.5


def test_empty_predictions():
    assert metrics([[[0,0,1,1]]],[[]])["recall"]==0


def test_iou_overlap():
    assert iou([0,0,2,2],[1,1,3,3])==pytest.approx(1/7)
