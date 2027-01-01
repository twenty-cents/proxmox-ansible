# -*- coding: utf-8 -*-
from __future__ import annotations

from ansible import constants as C
from ansible.plugins.callback import CallbackBase
from ansible.utils.color import stringc

DOCUMENTATION = """
    name: service_status_color
    type: notification
    short_description: Displays service state and status in color
    description:
      - Intercepts the C(service_status_display) fact and prints
        C(state=running) / C(status=enabled) in green, and any other value in red.
"""


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "service_status_color"
    CALLBACK_NEEDS_ENABLED = True

    def v2_runner_on_ok(self, result):
        facts = result._result.get("ansible_facts") or {}
        info = facts.get("service_status_display")
        if not isinstance(info, dict):
            return

        host = result._host.get_name()
        service = info.get("service", "service")
        state = str(info.get("state", "unknown"))
        status = str(info.get("status", "unknown"))

        if state == "absent" and status == "absent":
            msg = f"    {host} => {service}: {stringc('service not installed', C.COLOR_ERROR)}"
        else:
            state_color = C.COLOR_OK if state == "running" else C.COLOR_ERROR
            status_color = C.COLOR_OK if status == "enabled" else C.COLOR_ERROR
            msg = (
                f"    {host} => {service}: "
                f"state={stringc(state, state_color)}, "
                f"status={stringc(status, status_color)}"
            )

        self._display.display(msg)
