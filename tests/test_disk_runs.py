#!/usr/bin/env python3
"""Exhaustive check of bounded DOS logical-sector run geometry."""
import unittest

class Runs(unittest.TestCase):
    def test_runs(self):
        for total, side, skip in ((640,8,0),(1989,13,1),(20160,None,0)):
            for start in range(total):
                for requested in (1,2,7,8,9,13,16,33):
                    remaining=min(requested,total-start)
                    pos=start
                    end=start+remaining
                    while remaining:
                        n=min(8,remaining)
                        if side:
                            n=min(n,side-pos%side)
                            self.assertEqual(pos//side+skip,(pos+n-1)//side+skip)
                        self.assertGreater(n,0)
                        self.assertLessEqual(n*512,4096)
                        self.assertLessEqual(0x2000+n*512,0x3000)
                        self.assertLessEqual((pos+n)*2,total*2)
                        pos+=n
                        remaining-=n
                    self.assertEqual(pos,end)

if __name__=="__main__":
    unittest.main()
