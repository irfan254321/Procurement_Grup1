"""Explicit human decisions for existing end-to-end procurement fixtures."""
from agents.approval import decision


def approve_pending(world):
    for draft in world.get("procurement_drafts", {}).values():
        if draft["state"] == "pending":
            decision(world, {"rfq": draft["rfq"], "run_id": world.get("run_id"),
                             "revision": draft["revision"], "action": "approve"}, "fixture-admin-biz")


def legacy_world(*args, **kwargs):
    import agent
    return agent.new_world(*args, **kwargs, calendar_enabled=False)
