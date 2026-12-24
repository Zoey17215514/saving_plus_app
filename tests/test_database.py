"""Run with:  python -m unittest discover -s tests -v"""

import os
import tempfile
import unittest

from saving_plus.database import Database
from saving_plus import utils


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.tmp.name, "t.db"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_defaults_seeded(self):
        self.assertEqual(self.db.account_names(), ["Cash", "Bank", "Card"])
        self.assertIn("Food", self.db.category_names("Expense"))
        self.assertIn("Salary", self.db.category_names("Income"))

    def test_totals_ignore_transfers(self):
        self.db.add_tx("2026-12-01", "Income", 3000, "Salary", "Bank")
        self.db.add_tx("2026-12-05", "Expense", 120.5, "Food", "Cash")
        self.db.add_tx("2026-12-06", "Transfer", 500, "Transfer", "Bank", "", "Cash")
        self.assertEqual(self.db.totals("2026-12"), (3000.0, 120.5))
        self.assertEqual(self.db.totals("2026-11"), (0.0, 0.0))

    def test_balances_with_transfer_and_initial(self):
        self.db.add_account("Savings", 1000)
        self.db.add_tx("2026-12-01", "Income", 3000, "Salary", "Bank")
        self.db.add_tx("2026-12-05", "Expense", 100, "Food", "Cash")
        self.db.add_tx("2026-12-06", "Transfer", 500, "Transfer", "Bank", "", "Savings")
        bal = self.db.balances()
        self.assertEqual(bal["Bank"], 2500)
        self.assertEqual(bal["Cash"], -100)
        self.assertEqual(bal["Savings"], 1500)

    def test_delete_account_rules(self):
        self.db.add_tx("2026-12-05", "Expense", 10, "Food", "Cash")
        self.assertIsNotNone(self.db.delete_account("Cash"))   # in use
        self.assertIsNone(self.db.delete_account("Card"))      # unused
        self.assertNotIn("Card", self.db.account_names())

    def test_edit_and_delete(self):
        tid = self.db.add_tx("2026-12-05", "Expense", 10, "Food", "Cash", "x")
        self.db.update_tx(tid, "2026-12-06", "Expense", 20, "Bills", "Bank", "y")
        row = self.db.get_tx(tid)
        self.assertEqual((row["date"], row["amount"], row["category"]),
                         ("2026-12-06", 20, "Bills"))
        self.db.delete_tx(tid)
        self.assertIsNone(self.db.get_tx(tid))

    def test_search_and_filter(self):
        self.db.add_tx("2026-12-05", "Expense", 10, "Food", "Cash", "nasi lemak")
        self.db.add_tx("2026-12-06", "Income", 50, "Bonus", "Bank")
        self.assertEqual(len(self.db.month_tx("2026-12", "lemak")), 1)
        self.assertEqual(len(self.db.month_tx("2026-12", ttype="Income")), 1)

    def test_trend_and_daily(self):
        self.db.add_tx("2026-11-10", "Expense", 40, "Food", "Cash")
        self.db.add_tx("2026-12-10", "Income", 100, "Bonus", "Bank")
        t = self.db.trend(2026, 12, 3)
        self.assertEqual([x[0] for x in t], ["2026-10", "2026-11", "2026-12"])
        self.assertEqual((t[1][3], t[1][4]), (0.0, 40.0))
        self.assertEqual(self.db.daily_totals("2026-12"), {10: [100.0, 0.0]})

    def test_budget_and_category_delete(self):
        self.db.set_budget("Food", 300)
        self.assertEqual(self.db.budgets(), {"Food": 300})
        self.db.set_budget("Food", 0)
        self.assertEqual(self.db.budgets(), {})
        self.db.set_budget("Bills", 50)
        self.db.delete_category("Bills", "Expense")
        self.assertEqual(self.db.budgets(), {})

    def test_sample_data_and_reset(self):
        self.db.load_sample_data()
        self.assertGreater(len(self.db.all_tx()), 50)
        self.db.reset()
        self.assertEqual(len(self.db.all_tx()), 0)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.tmp.name, "t.db"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_next_occurrence(self):
        self.assertEqual(utils.next_occurrence("2026-01-31", "Monthly", 31), "2026-02-28")
        self.assertEqual(utils.next_occurrence("2026-02-28", "Monthly", 31), "2026-03-31")
        self.assertEqual(utils.next_occurrence("2026-12-30", "Weekly"), "2027-01-06")
        self.assertEqual(utils.next_occurrence("2028-02-29", "Yearly", 29), "2029-02-28")
        self.assertEqual(utils.next_occurrence("2026-12-31", "Daily"), "2027-01-01")

    def test_recurring_backfills_and_advances(self):
        self.db.add_recurring("Expense", 10, "Bills", "Bank", "net", "Monthly", "2026-10-15")
        self.assertEqual(self.db.process_recurring("2026-12-20"), 3)   # Oct, Nov, Dec
        self.assertEqual(len(self.db.all_tx()), 3)
        self.assertEqual(self.db.process_recurring("2026-12-20"), 0)   # nothing twice
        self.assertEqual(self.db.recurring_list()[0]["next_date"], "2027-01-15")
        self.assertEqual(self.db.process_recurring("2027-01-15"), 1)

    def test_recurring_pause_and_end(self):
        rid = self.db.add_recurring("Income", 5, "Bonus", "Cash", "", "Weekly", "2026-12-01",
                                    end_date="2026-12-10")
        self.assertEqual(self.db.process_recurring("2026-12-31"), 2)   # 1st and 8th only
        self.assertEqual(self.db.recurring_list()[0]["active"], 0)
        rid2 = self.db.add_recurring("Income", 5, "Bonus", "Cash", "", "Daily", "2027-01-01")
        self.db.set_recurring_active(rid2, False)
        self.assertEqual(self.db.process_recurring("2027-02-01"), 0)

    def test_goals(self):
        gid = self.db.add_goal("Trip", 1000, 100, "2027-06-01")
        self.db.adjust_goal(gid, 250)
        self.db.adjust_goal(gid, -9999)
        self.assertEqual(self.db.goals()[0]["saved"], 0)
        self.db.update_goal(gid, "Big trip", 2000, None)
        self.assertEqual((self.db.goals()[0]["name"], self.db.goals()[0]["target"]), ("Big trip", 2000))
        self.db.delete_goal(gid)
        self.assertEqual(self.db.goals(), [])

    def test_pin(self):
        self.assertFalse(self.db.has_pin())
        self.db.set_pin("1234")
        self.assertTrue(self.db.has_pin())
        self.assertTrue(self.db.check_pin("1234"))
        self.assertFalse(self.db.check_pin("1111"))
        self.assertNotIn("1234", self.db.get_setting("pin_hash"))
        with self.assertRaises(ValueError):
            self.db.set_pin("12")
        self.db.clear_pin()
        self.assertFalse(self.db.has_pin())

    def test_update_account_renames_everywhere(self):
        self.db.add_tx("2026-12-01", "Expense", 5, "Food", "Cash", "")
        self.db.add_tx("2026-12-02", "Transfer", 5, "Transfer", "Bank", "", "Cash")
        self.assertIsNone(self.db.update_account("Cash", "Wallet", 50))
        self.assertIn("Wallet", self.db.account_names())
        self.assertEqual(self.db.balances()["Wallet"], 50 - 5 + 5)
        self.assertIsNotNone(self.db.update_account("Wallet", "Bank", 0))   # name taken

    def test_csv_roundtrip_and_bad_rows(self):
        self.db.load_sample_data()
        n = len(self.db.all_tx())
        path = os.path.join(self.tmp.name, "e.csv")
        self.db.export_csv(path)
        other = Database(os.path.join(self.tmp.name, "o.db"))
        self.assertEqual(other.import_csv(path), (n, 0))
        self.assertEqual(other.totals("2026-12"), self.db.totals("2026-12"))
        other.close()
        bad = os.path.join(self.tmp.name, "b.csv")
        with open(bad, "w") as fh:
            fh.write("Date,Type,Category,Account,To account,Amount,Note\n"
                     "2026-12-01,Expense,Food,Cash,,10,ok\n"
                     "not-a-date,Expense,Food,Cash,,10,bad date\n"
                     "2026-12-01,Expense,Food,Cash,,-5,bad amount\n"
                     "2026-12-01,Transfer,,Cash,Cash,5,same account\n")
        fresh = Database(os.path.join(self.tmp.name, "f.db"))
        self.assertEqual(fresh.import_csv(bad), (1, 3))
        fresh.close()
        wrong = os.path.join(self.tmp.name, "w.csv")
        with open(wrong, "w") as fh:
            fh.write("a,b\n1,2\n")
        with self.assertRaises(ValueError):
            self.db.import_csv(wrong)

    def test_backup_restore(self):
        self.db.add_tx("2026-12-01", "Income", 100, "Bonus", "Cash")
        path = os.path.join(self.tmp.name, "b.db")
        self.db.backup(path)
        self.db.reset()
        self.assertEqual(len(self.db.all_tx()), 0)
        self.db.restore(path)
        self.assertEqual(len(self.db.all_tx()), 1)
        junk = os.path.join(self.tmp.name, "junk.db")
        with open(junk, "w") as fh:
            fh.write("not a database")
        with self.assertRaises(ValueError):
            self.db.restore(junk)

    def test_all_time_search(self):
        self.db.add_tx("2026-01-01", "Expense", 5, "Food", "Cash", "pizza")
        self.db.add_tx("2026-06-01", "Expense", 5, "Food", "Cash", "pizza")
        self.assertEqual(len(self.db.month_tx(None, "pizza")), 2)
        self.assertEqual(len(self.db.month_tx("2026-06", "pizza")), 1)
        self.assertEqual(len(self.db.year_summary(2026)), 12)


class UtilTests(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(utils.parse_amount("1,250.5"), 1250.5)
        self.assertIsNone(utils.parse_amount("-3"))
        self.assertIsNone(utils.parse_amount("abc"))
        self.assertIsNone(utils.parse_amount("nan"))
        self.assertEqual(utils.parse_date("2026-12-21"), "2026-12-21")
        self.assertIsNone(utils.parse_date("21/12/2026"))

    def test_month_shift(self):
        self.assertEqual(utils.shift_month(2026, 1, -1), (2025, 12))
        self.assertEqual(utils.shift_month(2026, 12, 1), (2027, 1))

    def test_money(self):
        self.assertEqual(utils.format_money(-1234.5, "RM"), "-RM 1,234.50")
        self.assertEqual(utils.format_money(5, "$", sign=True), "+$ 5.00")
        self.assertEqual(utils.abbreviate(1500), "1.5k")


if __name__ == "__main__":
    unittest.main()
