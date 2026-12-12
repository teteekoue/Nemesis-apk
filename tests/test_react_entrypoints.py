"""Do not reopen legacy Android screens through notification entrypoints."""
import unittest
from pathlib import Path

class ReactEntryPointTests(unittest.TestCase):
    def test_notifications_only_open_react(self):
        root=Path(__file__).resolve().parents[1]/'app/src/main/java/com/nemesis/apk'
        for name in ('AppTaskNotifications.kt','AutomationExecutionService.kt','NemesisApplication.kt','NemesisService.kt'):
            source=(root/name).read_text(encoding='utf8')
            self.assertNotIn('MainActivity::class.java',source,name)
            self.assertIn('ReactActivity::class.java',source,name)
