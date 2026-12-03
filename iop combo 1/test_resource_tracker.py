import unittest

from resource_tracker import ResourceTracker


class ResourceTrackerTests(unittest.TestCase):
    def test_spends_all_resources_and_resets_to_turn_start(self) -> None:
        tracker = ResourceTracker(12, 6, 4)

        tracker.spend((3, 1, 2))
        self.assertEqual(tracker.remaining, (9, 5, 2))

        tracker.reset_turn()
        self.assertEqual(tracker.remaining, (12, 6, 4))

    def test_spending_does_not_make_resources_negative(self) -> None:
        tracker = ResourceTracker(2, 1, 0)

        tracker.spend((4, 2, 1))

        self.assertEqual(tracker.remaining, (0, 0, 0))

    def test_reconfiguring_resources_starts_a_fresh_turn(self) -> None:
        tracker = ResourceTracker(12, 6, 6)
        tracker.spend((5, 2, 1))

        tracker.configure(10, 4, 3)

        self.assertEqual(tracker.remaining, (10, 4, 3))
        tracker.reset_turn()
        self.assertEqual(tracker.remaining, (10, 4, 3))


if __name__ == "__main__":
    unittest.main()
