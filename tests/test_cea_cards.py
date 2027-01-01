"""Two calculations at once do not disturb each other: a card that rocketcea holds already is not added again."""
import sys
from concurrent.futures import ThreadPoolExecutor

from bsep_sim.thermochem import cea


def test_a_held_card_is_left_alone_and_a_changed_one_replaces_it():
    cards = {}
    cea.add_card(cards, "A", "fuel A C 1 wt%=100.\n\nfuel B H 2")
    held = cards["A"]
    cea.add_card(cards, "A", "fuel A C 1 wt%=100.\nfuel B H 2")
    assert cards["A"] is held
    cea.add_card(cards, "A", "fuel A C 2 wt%=100.")
    assert cards["A"] == [" fuel A C 2 wt%=100. "]


def test_the_same_pair_is_calculated_in_threads_without_an_error():
    src, old = next(iter(cea.IPA_DFH_LIQ)), sys.getswitchinterval()

    def run(k):
        return cea.performance(40e5, 1.0 + 0.002 * (k % 300), 5.0, src).isp_vac
    want = [run(k) for k in range(300)]
    sys.setswitchinterval(1e-5)                       # threads change often, which a loaded server does too
    try:
        with ThreadPoolExecutor(4) as ex:
            got = list(ex.map(run, range(3000)))
    finally:
        sys.setswitchinterval(old)
    assert got == [want[k % 300] for k in range(3000)]
