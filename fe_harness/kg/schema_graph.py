"""Schema graph built from the dataset registry.

Nodes:
  Table(name, role, grain, temporal_column, arrival_lag, n_rows)
  Column(table.col, dtype, n_distinct, n_missing)
  Entity(name) — pulled from the ontology
  Concept(name) — pulled from the ontology

Edges:
  HAS_COLUMN  Table → Column
  FK          Column → Column
  SAME_ENTITY Column → Entity
  TEMPORAL_BEFORE Table → Table  (when joined.temporal_column always > base.temporal_column)
  AVAILABLE_AT Column → 'auth_time' | 'clearing_time' | 'post_settlement'

The graph is stored in SQLite (kg_nodes, kg_edges) so it survives between
CLI invocations. NetworkX is built on demand for graph algorithms.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import networkx as nx

from ..datasets import Registry
from ..memory import FeatureLedger
from .ontology import Ontology


def build_graph(reg: Registry, ont: Ontology) -> nx.DiGraph:
    g = nx.DiGraph()

    # 1) Table nodes + Column nodes
    for ds in reg.datasets:
        tnode = f"table::{ds.name}"
        g.add_node(tnode, kind="table", label=ds.name, role=ds.role,
                   grain=ds.grain, temporal_column=ds.temporal_column,
                   arrival_lag_days=ds.arrival_lag_days,
                   n_rows=ds.n_rows, primary_key=ds.primary_key)
        for col in ds.columns:
            if "error" in col:
                continue
            cnode = f"col::{ds.name}.{col['name']}"
            g.add_node(cnode, kind="column",
                       label=f"{ds.name}.{col['name']}",
                       table=ds.name, column=col["name"],
                       dtype=col["dtype"], n_unique=col["n_unique"],
                       n_missing=col["n_missing"])
            g.add_edge(tnode, cnode, kind="HAS_COLUMN")

    # 2) FK edges (column -> column)
    for ds in reg.datasets:
        for col, target in (ds.references or {}).items():
            if "." not in target:
                continue
            tgt_tbl, tgt_col = target.split(".", 1)
            src = f"col::{ds.name}.{col}"
            dst = f"col::{tgt_tbl}.{tgt_col}"
            if g.has_node(src) and g.has_node(dst):
                g.add_edge(src, dst, kind="FK")

    # 3) Entity nodes from ontology + SAME_ENTITY edges
    for ent, meta in (ont.entities() or {}).items():
        enode = f"entity::{ent}"
        g.add_node(enode, kind="entity", label=ent,
                   identity_stability=meta.get("identity_stability", ""),
                   typical_features=meta.get("typical_features", []))
        for rep in (meta.get("represented_by") or []):
            if isinstance(rep, str) and "." in rep and "+" not in rep:
                col_node = f"col::{rep}"
                if g.has_node(col_node):
                    g.add_edge(col_node, enode, kind="SAME_ENTITY")

    # 4) Concept nodes
    for cname, cmeta in (ont.data.get("concepts") or {}).items():
        cnode = f"concept::{cname}"
        g.add_node(cnode, kind="concept", label=cname,
                   description=cmeta.get("description", ""),
                   common_features=cmeta.get("common_features", []),
                   risk_buckets=cmeta.get("risk_buckets"))

    # 5) TEMPORAL_BEFORE: edges from fact tables to lifecycle/label tables
    fact_tables = [d for d in reg.datasets if d.role == "fact" and d.temporal_column]
    for fact in fact_tables:
        fact_node = f"table::{fact.name}"
        for other in reg.datasets:
            if other.name == fact.name or other.role in {"dimension"}:
                continue
            if not other.temporal_column:
                continue
            other_node = f"table::{other.name}"
            g.add_edge(fact_node, other_node, kind="TEMPORAL_BEFORE",
                       lag=other.arrival_lag_days)

    return g


def persist_graph(g: nx.DiGraph, ledger: FeatureLedger, run_id: str) -> None:
    """Store nodes/edges in SQLite for the UI / CLI to query."""
    with ledger._conn() as c:
        c.execute("DELETE FROM kg_nodes WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM kg_edges WHERE run_id=?", (run_id,))
        for node_id, data in g.nodes(data=True):
            c.execute(
                "INSERT INTO kg_nodes(run_id, id, kind, label, props_json) "
                "VALUES (?,?,?,?,?)",
                (run_id, node_id, data.get("kind", ""),
                 data.get("label", node_id), json.dumps(data, default=str))
            )
        for src, dst, data in g.edges(data=True):
            c.execute(
                "INSERT INTO kg_edges(run_id, src, dst, kind, props_json) "
                "VALUES (?,?,?,?,?)",
                (run_id, src, dst, data.get("kind", ""),
                 json.dumps(data, default=str))
            )


def load_graph(ledger: FeatureLedger, run_id: str) -> nx.DiGraph:
    g = nx.DiGraph()
    with ledger._conn() as c:
        for r in c.execute("SELECT * FROM kg_nodes WHERE run_id=?", (run_id,)):
            props = json.loads(r["props_json"] or "{}")
            g.add_node(r["id"], **props)
        for r in c.execute("SELECT * FROM kg_edges WHERE run_id=?", (run_id,)):
            props = json.loads(r["props_json"] or "{}")
            g.add_edge(r["src"], r["dst"], **props)
    return g


# ---------------------------- query helpers ----------------------------
def join_path(g: nx.DiGraph, src_table: str, dst_table: str) -> list[dict]:
    """Find a column-level join path between two tables.

    Returns a list of [{from_col, to_col, kind}] hops, empty if none.
    Uses FK edges (which are column→column) plus HAS_COLUMN traversal."""
    # Build a table-level undirected projection over FK edges
    table_graph = nx.Graph()
    for src, dst, data in g.edges(data=True):
        if data.get("kind") == "FK":
            s_tbl = g.nodes[src].get("table")
            d_tbl = g.nodes[dst].get("table")
            if s_tbl and d_tbl:
                table_graph.add_edge(s_tbl, d_tbl, src_col=src, dst_col=dst)
    if src_table not in table_graph or dst_table not in table_graph:
        return []
    try:
        path = nx.shortest_path(table_graph, src_table, dst_table)
    except nx.NetworkXNoPath:
        return []
    hops = []
    for a, b in zip(path[:-1], path[1:]):
        e = table_graph.get_edge_data(a, b)
        s_col = g.nodes[e["src_col"]]
        d_col = g.nodes[e["dst_col"]]
        # orient so 'from' is on table a
        if s_col.get("table") == a:
            hops.append({"from_col": s_col["label"], "to_col": d_col["label"],
                         "kind": "FK"})
        else:
            hops.append({"from_col": d_col["label"], "to_col": s_col["label"],
                         "kind": "FK"})
    return hops


def tables_for_entity(g: nx.DiGraph, entity: str) -> list[str]:
    enode = f"entity::{entity}"
    if not g.has_node(enode):
        return []
    tables: set[str] = set()
    for src, _ in g.in_edges(enode):
        # src is a column node; find its table
        t = g.nodes[src].get("table")
        if t:
            tables.add(t)
    return sorted(tables)


def graph_summary(g: nx.DiGraph) -> dict:
    counts: dict[str, int] = {}
    for _, d in g.nodes(data=True):
        counts[d.get("kind", "?")] = counts.get(d.get("kind", "?"), 0) + 1
    edge_counts: dict[str, int] = {}
    for _, _, d in g.edges(data=True):
        edge_counts[d.get("kind", "?")] = edge_counts.get(d.get("kind", "?"), 0) + 1
    return {"nodes": counts, "edges": edge_counts,
            "total_nodes": g.number_of_nodes(),
            "total_edges": g.number_of_edges()}
