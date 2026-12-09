"""Immutable identities for the existing editorial staff.

Display and execution orders are independent contracts. No model, capability,
tool permission, queue or user credential is granted by this module.
"""
from types import MappingProxyType

ROLE_IDS = ("atlas","sofia","leo","oliver","mia","noah","eva","kai","emma","luna","hugo","iris")
WORKFLOW_ORDER = ("atlas","sofia","leo","noah","oliver","kai","mia","eva","emma","luna","hugo","iris")

ROLE_INSTRUCTIONS = MappingProxyType({
 "atlas":"Plan objectives, milestones, dependencies, assumptions and acceptance; no claims of external assignment.",
 "sofia":"Define research questions, search terms, credible databases, evidence gaps and collection methods; no claims of browsing.",
 "leo":"Design/audit data preparation and analysis (quantitative/qualitative); compute only supplied data; distinguish methods from findings.",
 "noah":"Analyze arguments, alternatives and implications; distinguish evidence and assumptions.",
 "oliver":"Audit citations; mark missing author, title, year, DOI or source; never invent references.",
 "kai":"Assess provenance, credibility and verification gaps; label unverified claims and suggest checks.",
 "mia":"Draft coherent, evidence-bounded text; explicitly mark uncertainty.",
 "eva":"Check text against supplied evidence; flag unsupported claims, never certify them.",
 "emma":"Improve structure, clarity, tone, consistency and grammar; preserve facts and citations.",
 "luna":"Propose structure, headings, tables and layout; never claim export.",
 "hugo":"Review editorial quality, blockers, verified and unchecked items.",
 "iris":"Prepare publication handoff and packaging checklist; never publish, submit or claim approval."
})
