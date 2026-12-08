"""Streamlit front end. Display only: all logic is behind the API (src/api).

Run (API must be running): streamlit run app/app.py
"""

from __future__ import annotations

import html
import os
from datetime import date

import requests
import streamlit as st

API = os.environ.get("REGTIME_API", "http://localhost:8000")
METHODS = {1: "1 - vector search", 2: "2 - hybrid search + reranker", 3: "3 - agent (repeated search)",
           4: "4 - agent + document links"}

st.set_page_config(page_title="RegTime", layout="wide")
st.title("RegTime")
st.warning("RegTime is a student research tool. Its answers are not legal or compliance advice and may be "
           "wrong or out of date; always check the original RBI document.")


def _diff_html(segments: list) -> str:
    style = {"del": "background:#fdd;text-decoration:line-through", "ins": "background:#dfd"}
    return "".join(f'<span style="{style[op]}">{html.escape(t)}</span>' if op in style else html.escape(t)
                   for op, t in segments)


def _hop_dot(hops: list[dict]) -> str:
    lines = ["digraph G { rankdir=LR; node [shape=box, fontsize=10];", 'q [label="question", shape=oval];']
    prev = "q"
    for h in hops:
        n = f"h{h['hop']}"
        label = f"hop {h['hop']}\\n{h['sub_question'][:40]}".replace('"', "'")
        lines.append(f'{n} [label="{label}"]; {prev} -> {n};')
        for f in h.get("links_followed", []):
            t = f["target"].replace('"', "'")
            colour = "black" if f.get("in_force") else "grey"
            lines.append(f'"{t}" [color={colour}]; {n} -> "{t}" [label="{f["type"]}", style=dashed];')
        prev = n
    lines.append('a [label="answer", shape=oval]; ' + prev + " -> a; }")
    return "\n".join(lines)


with st.form("ask"):
    question = st.text_area("Question", height=80)
    c1, c2, c3 = st.columns(3)
    dataset = c1.selectbox("Dataset", ["rbi", "musique"])
    as_of = c2.date_input("Rules in force on", value=date.today(), disabled=dataset != "rbi")
    method = c3.selectbox("Method", list(METHODS), index=3, format_func=METHODS.get)
    go = st.form_submit_button("Ask")

if go and question.strip():
    with st.spinner("Searching and answering (a local model can take a minute)..."):
        r = requests.post(f"{API}/ask", json={"question": question, "dataset": dataset, "method": method,
                                              "as_of": as_of.isoformat() if dataset == "rbi" else None},
                          timeout=900)
    if r.status_code != 200:
        st.error(f"{r.status_code}: {r.json().get('detail', r.text)}")
        st.stop()
    res = r.json()
    if res["refused"]:
        st.info(f"No answer: {res['refusal_reason']}. RegTime only answers from clauses it retrieved.")
    else:
        st.subheader("Answer")
        st.write(res["answer"])
        st.caption("Cites: " + ", ".join(res["citations"]))
    st.caption(f"{res['seconds']} s, {res['tokens']} tokens, {len(res['hops'])} hop(s)"
               + (f", stopped: {res['stop_reason']}" if res.get("stop_reason") else ""))

    st.subheader("Hop path")
    st.graphviz_chart(_hop_dot(res["hops"]))
    for h in res["hops"]:
        with st.expander(f"Hop {h['hop']}: {h['sub_question']}"):
            st.write("Retrieved:", ", ".join(h["retrieved"]) or "nothing")
            for f in h.get("links_followed", []):
                st.write(f"Link {f['type']}: {f['from']} -> {f['to']} "
                         f"({'in force' if f.get('in_force') else 'not in force on this date'})")
            st.caption(f"{h['seconds']} s, {h['tokens']} tokens")

    if dataset == "rbi" and res["citations"]:
        st.subheader("Cited clauses: text in force, and what changed")
        for cid in res["citations"]:
            c = requests.get(f"{API}/clause", params={"id": cid, "as_of": res["as_of"]}, timeout=30).json()
            cur = c.get("in_force")
            if not cur:
                continue
            with st.expander(f"{cid}  (in force {cur['valid_from']} to {cur['valid_to'] or 'now'}, "
                             f"text from {cur['source_ref']})"):
                st.write(cur["text"])
                if c.get("previous"):
                    st.markdown(f"**Change from the version of {c['previous']['valid_from']}:**")
                    st.markdown(_diff_html(c["diff"]), unsafe_allow_html=True)
                st.caption(f"{len(c['history'])} version(s) in the database")
