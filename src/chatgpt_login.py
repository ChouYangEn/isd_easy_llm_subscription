"""相容層：``chatgpt_login`` 已併入 ``isd_easy_llm_subscription.codex``（isd_easy_llm_subscription 0.6.0）。

``import chatgpt_login`` 拿到的就是 ``isd_easy_llm_subscription.codex`` 這個模組物件本身（不是複本），
所以舊程式的 ``mock.patch.object(chatgpt_login, …)`` 也會打到真正的模組。請改用新名字；舊名之後會移除。
"""
from __future__ import annotations

import sys
import warnings

from isd_easy_llm_subscription import codex as _impl

warnings.warn("chatgpt_login 已併入 isd_easy_llm_subscription.codex；請改成 from isd_easy_llm_subscription import codex "
              "（chatgpt_login has moved to isd_easy_llm_subscription.codex）", DeprecationWarning, stacklevel=2)
sys.modules[__name__] = _impl
