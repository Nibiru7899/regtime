"""Link extraction on made-up text."""

from src.ingest.amendments import Change
from src.ingest.clauses import split_clauses
from src.ingest.links import Link, change_links, definition_links, reference_links

DOC = """\
1. Definitions.
(1) "widget" means a small device.
2. A lender may lend widgets subject to paragraph 3.
3. Limits apply as in paragraph 9.
4. Staff loans follow paragraph 2 of the Reserve Bank of India (Gadget Banks - Staff) Directions, 2099.
5. Records follow the Reserve Bank of India (Gadget Banks - Records) Directions, 2099.
6. Without prejudice to para 3and 4 and paragraph 2of these rules.
"""
TITLES = {"Reserve Bank of India (Gadget Banks - Staff) Directions, 2099": "STAFF/1"}


def test_reference_links():
    clauses = split_clauses("D", DOC)
    known = {c.clause_id for c in clauses} | {"STAFF/1:2"}
    links, unresolved = reference_links(clauses, known, TITLES)
    assert Link("D:2", "D:3", "refers_to") in links
    assert Link("D:4", "STAFF/1", "refers_to") in links
    assert Link("D:4", "STAFF/1:2", "refers_to") in links
    reasons = {(u.from_clause, u.reason) for u in unresolved}
    assert ("D:3", "no clause D:9") in reasons  # paragraph 9 does not exist
    assert ("D:5", "title not in manifest") in reasons
    # A missing space ("3and", "2of") must not glue lower-case letters onto the number.
    assert Link("D:6", "D:3", "refers_to") in links and Link("D:6", "D:2", "refers_to") in links


def test_definition_links():
    links = definition_links(split_clauses("D", DOC))
    assert Link("D:1(1)", "D:2", "defines") in links


def test_change_links():
    changes = [Change("A", "D", "replace", "3"), Change("A", "D", "delete", "4"),
               Change("A", "D", "insert", "3A", anchor_para="3")]
    assert [l.type for l in change_links(changes)] == ["amends", "deletes", "inserts"]
