"""相容層：``claude_subscription`` 已併入 ``isd_easy_llm_subscription.claude``（isd_easy_llm_subscription 0.6.0）。

``import claude_subscription`` 拿到的就是 ``isd_easy_llm_subscription.claude`` 這個模組物件本身（不是複本），
所以舊程式的 ``mock.patch.object(claude_subscription, …)`` 也會打到真正的模組。請改用新名字；舊名之後會移除。
"""
from __future__ import annotations

import sys
import warnings

from isd_easy_llm_subscription import claude as _impl

if __name__ == "__main__":     # python claude_subscription.py …（舊用法）照樣能跑
    raise SystemExit(_impl._main())

warnings.warn("claude_subscription 已併入 isd_easy_llm_subscription.claude；請改成 from isd_easy_llm_subscription import claude "
              "（claude_subscription has moved to isd_easy_llm_subscription.claude）", DeprecationWarning, stacklevel=2)
sys.modules[__name__] = _impl
