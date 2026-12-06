import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from experiments.scripts.generate_dataset import generate

class PhysicalDatasetTest(unittest.TestCase):
    def test_hundred_documents_have_balanced_sizes_and_schools(self):
        sizes=(("a",1000),("b",1100),("c",1200),("d",1300))
        with TemporaryDirectory() as directory, patch('experiments.scripts.generate_dataset.SIZES',sizes):
            manifest=generate(Path(directory),9101,100)
            files=manifest['files']
            self.assertEqual(len({f['file_id'] for f in files}),100)
            self.assertEqual(set(Counter(f['size_bytes'] for f in files).values()),{25})
            schools=Counter(f['school_id'] for f in files)
            self.assertEqual(len(schools),6)
            self.assertLessEqual(max(schools.values())-min(schools.values()),1)
            for size in sizes:
                self.assertEqual(len({f['school_id'] for f in files if f['size_bytes']==size[1]}),6)
