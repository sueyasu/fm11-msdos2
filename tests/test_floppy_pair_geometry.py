#!/usr/bin/env python3
"""Check the physical mapping contract for every DOS logical sector."""
import unittest

class PairGeometry(unittest.TestCase):
    def test_all_pairs(self):
        for logical, spt, skip, cylinders in ((640,16,0,40),(1989,26,1,77)):
            for lba in range(logical):
                a,b=2*lba,2*lba+1
                ta,ra=divmod(a,spt)
                tb,rb=divmod(b,spt)
                ta+=skip
                tb+=skip
                self.assertEqual(ta,tb)
                self.assertEqual(rb,ra+1)
                self.assertLess(ta,2*cylinders)
                self.assertLess(rb,spt)
                if skip:
                    self.assertGreaterEqual(ta,1)

if __name__=="__main__":
    unittest.main()
