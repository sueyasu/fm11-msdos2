#!/usr/bin/env python3
"""CLOCK record rollover model and assembly integration contracts."""
import unittest
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]

def tick(record):
    day, minute, hour, hundredth, second = record
    hundredth += 2
    if hundredth >= 100:
        hundredth -= 100
        second += 1
        if second == 60:
            second = 0
            minute += 1
            if minute == 60:
                minute = 0
                hour += 1
                if hour == 24:
                    hour = 0
                    day = (day + 1) & 0xffff
    return day, minute, hour, hundredth, second

class ClockTests(unittest.TestCase):
    def test_rollover(self):
        for initial, expected in [
            ((0,0,0,0,0),(0,0,0,2,0)),
            ((0,0,0,98,0),(0,0,0,0,1)),
            ((0,0,0,99,59),(0,1,0,1,0)),
            ((0,59,0,98,59),(0,0,1,0,0)),
            ((7,59,23,98,59),(8,0,0,0,0)),
        ]:
            self.assertEqual(tick(initial), expected)

    def test_calendar_day_counter(self):
        epoch = datetime(1980,1,1)
        for dt in (datetime(1980,2,28),datetime(1980,2,29),
                   datetime(1999,12,31),datetime(2026,12,31)):
            days = (dt-epoch).days
            actual = tick((days,59,23,98,59))
            self.assertEqual(epoch+timedelta(days=actual[0]),dt+timedelta(days=1))
            self.assertEqual(actual[1:],(0,0,0,0))

    def test_period(self):
        self.assertEqual(19200//(383+1),50)
        record = (0,0,0,0,0)
        for _ in range(50*60):
            record = tick(record)
        self.assertEqual(record,(0,1,0,0,0))

    def test_source_contracts(self):
        driver = (ROOT/"fm11/io/driver.asm").read_text()
        clock = (ROOT/"fm11/io/clock.inc").read_text()
        self.assertIn("CALL CLOCKINIT", driver)
        self.assertIn("MOV AL,14H", driver)
        self.assertIn("INCLUDE CLOCK.INC", driver)
        self.assertIn("PUSHF\n        CLI\n        REP MOVSB\n        POPF", driver)
        self.assertIn("LOOP CLKCOPY\n        POPF", driver)
        self.assertIn("OFFSET CLOCKISR",clock)
        self.assertIn("MOV DX,0FD3CH\n        MOV AL,1\n        OUT DX,AL\n        INC DX\n        MOV AL,127",clock)
        self.assertIn("MOV AL,40H",clock)
        self.assertIn("TEST AL,2",clock)
        self.assertIn("MOV AL,60H",clock)
        self.assertIn("ADD BYTE PTR CS:[CLOCKDATA+4],2",clock)
        self.assertIn("INC WORD PTR CS:[CLOCKDATA]",clock)
        self.assertNotIn("INT 21H",clock.upper())

if __name__ == "__main__":
    unittest.main()
