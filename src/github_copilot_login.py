"""相容層：``github_copilot_login`` 已併入 ``isd_easy_llm_subscription.copilot``（isd_easy_llm_subscription 0.6.0）。

``import github_copilot_login`` 拿到的就是 ``isd_easy_llm_subscription.copilot`` 這個模組物件本身（不是複本），
所以舊程式的 ``mock.patch.object(github_copilot_login, …)`` 也會打到真正的模組。請改用新名字；舊名之後會移除。
"""
from __future__ import annotations

import sys
import warnings

from isd_easy_llm_subscription import copilot as _impl

warnings.warn("github_copilot_login 已併入 isd_easy_llm_subscription.copilot；請改成 from isd_easy_llm_subscription import copilot "
              "（github_copilot_login has moved to isd_easy_llm_subscription.copilot）", DeprecationWarning, stacklevel=2)
sys.modules[__name__] = _impl
