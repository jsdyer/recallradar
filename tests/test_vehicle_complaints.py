import sqlite3
import unittest
from scripts.vehicle_complaints import aggregate, complaint, campaign


class VehicleSeries(unittest.TestCase):
    def test_component_counts_drop_private_fields_and_deduplicate(self):
        fields = [b'private']*51
        fields[1]=b'1234'
        fields[3:6]=[b'MAKE',b'MODEL',b'2015']
        fields[7],fields[11],fields[16],fields[45]=b'20160219',b'STEERING:WHEEL',b'20160401',b'V'
        c = complaint(fields,b'20211231')
        self.assertEqual(c,('MAKE','MODEL',2015,1234,201604,201602,'STEERING'))
        r=[b'private']*26
        r[1:5]=[b'16V123000',b'MAKE',b'MODEL',b'2015']
        r[6],r[10],r[15]=b'BRAKES',b'V',b'20160301'
        recall = campaign(r,b'20211231')
        self.assertEqual(recall,('MAKE','MODEL',2015,'16V123000','2016-03-01','BRAKES'))
        db=sqlite3.connect(':memory:')
        try:
            self.assertEqual(aggregate(db,[c,c,(*c[:-1],'BRAKES')],[recall]),1)
            self.assertEqual(db.execute("SELECT SUM(filed) FROM counts WHERE part='*'").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT SUM(events) FROM counts WHERE part!='*'").fetchone(),(2,))
        finally:
            db.close()
        fields[7]=b'20161399'
        self.assertEqual(complaint(fields,b'20211231')[5],0)
        fields[45]=b'T'
        self.assertIsNone(complaint(fields,b'20211231'))
