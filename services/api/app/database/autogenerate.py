"""Protect existing database-only objects during Alembic autogeneration.

Intentional drops require an explicit reviewed migration. This does not alter
manual migrations and does not replace review of generated changes.
"""
def include_object(obj,name,type_,reflected,compare_to):
    if reflected and compare_to is None and type_ in {'table','column','index','unique_constraint','foreign_key_constraint','check_constraint'}:
        return False
    return True
