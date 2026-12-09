#!/usr/bin/env python3
import unittest

class DriveMapping(unittest.TestCase):
    def test_fixed(self):
        expected=[(0,d) for d in range(4)]+[(1,d) for d in range(4)]+[(2,d) for d in range(4)]
        self.assertEqual([(u>>2,u&3) for u in range(12)],expected)
        self.assertEqual([1+(m<<2) for m in range(3)],[1,5,9])
        self.assertEqual([m*4+d for m,d in expected[:8]],list(range(8)))

if __name__=="__main__":
    unittest.main()
