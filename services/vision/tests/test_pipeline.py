import sys
from pathlib import Path
import unittest
import cv2
import numpy as np
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pipeline import decode_image, rank_candidates
from main import app

class VisionTests(unittest.TestCase):
    def test_image_validation(self):
        with self.assertRaises(ValueError): decode_image(b'not an image')
        _, encoded=cv2.imencode('.png',np.zeros((32,48,3),dtype=np.uint8))
        self.assertEqual(decode_image(encoded.tobytes()).shape,(32,48,3))
    def test_exact_barcode_and_unknown(self):
        cat=[{'id':'a','name':'Rice','barcode':'123','aliases':[]}]
        self.assertFalse(rank_candidates(cat,barcodes=['123'])['unknown'])
        self.assertTrue(rank_candidates(cat,text='unrelated')['unknown'])
    def test_embedding_dimension_mismatch_rejected(self):
        with self.assertRaises(ValueError): rank_candidates([{'id':'a','name':'Rice','embedding':[1,2]}],embedding=np.array([1,2,3]))
    def test_missing_model_is_not_faked(self):
        _, encoded=cv2.imencode('.png',np.zeros((32,48,3),dtype=np.uint8))
        res=TestClient(app).post('/inference',files={'file':('test.png',encoded.tobytes(),'image/png')})
        self.assertEqual(res.status_code,503)
