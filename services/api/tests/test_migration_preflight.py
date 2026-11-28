import importlib.util
from pathlib import Path
import unittest

path=Path(__file__).resolve().parents[1]/'alembic'/'versions'/'0001_initial_schema.py'
spec=importlib.util.spec_from_file_location('initial_migration',path)
module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

class Result:
    def __init__(self,schema=None,rows=None): self.schema=schema; self.rows=rows
    def scalar_one(self): return self.schema
    def scalars(self): return self
    def all(self): return self.rows

class Connection:
    def __init__(self,schema='public',rows=()): self.schema=schema; self.rows=rows; self.calls=0
    def execute(self,sql,parameters=None):
        self.calls+=1
        return Result(schema=self.schema) if self.calls==1 else Result(rows=self.rows)

class PreflightTests(unittest.TestCase):
    def test_empty_public_schema_allowed(self): module.preflight(Connection())
    def test_existing_relations_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'users'): module.preflight(Connection(rows=['users']))
    def test_unexpected_search_path_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'search_path'): module.preflight(Connection(schema='other'))
