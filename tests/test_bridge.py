import runpy
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "ayugram_chatgpt.plugin"


class Dialog:
    instances = []

    def __init__(self, _activity):
        self.items = None
        self.buttons = {}
        self.editor = None
        self.dismissed = None
        self.native = Mock()
        self.instances.append(self)

    def set_title(self, title):
        self.title = title

    def set_message(self, message):
        self.message = message

    def set_items(self, labels, callback):
        self.items = (labels, callback)

    def set_view(self, editor):
        self.editor = editor

    def set_positive_button(self, _label, callback):
        self.buttons["share"] = callback

    def set_neutral_button(self, _label, callback):
        self.buttons["copy"] = callback

    def set_negative_button(self, _label, callback):
        self.buttons["cancel"] = callback

    def set_on_dismiss_listener(self, callback):
        self.dismissed = callback

    def create(self):
        pass

    def get_dialog(self):
        return self.native

    def show(self):
        pass

    def dismiss(self):
        self.dismissed(self)


def java_module(name, **bindings):
    module = ModuleType(name)
    vars(module).update(bindings)
    return module


class BridgeTests(unittest.TestCase):
    def setUp(self):
        Dialog.instances.clear()
        self.add = Mock()
        self.queue = []
        self.activity = Mock()
        self.activity.isFinishing.return_value = False
        self.activity.isDestroyed.return_value = False
        self.fragment = Mock()
        self.fragment.getParentActivity.return_value = self.activity
        self.bulletin = Mock()
        self.intent = Mock()
        self.intent.ACTION_SEND = "android.intent.action.SEND"
        self.intent.EXTRA_TEXT = "android.intent.extra.TEXT"
        self.clip_data = Mock()
        self.extras = Mock()
        self.input = SimpleNamespace(TYPE_CLASS_TEXT=1, TYPE_TEXT_FLAG_MULTI_LINE=2,
                                     TYPE_TEXT_FLAG_NO_SUGGESTIONS=4)
        self.editor = Mock()
        self.controller = Mock()
        self.get_controller = Mock(return_value=self.controller)
        modules = {
            "android.content": java_module("android.content", Intent=self.intent,
                                           ClipData=self.clip_data,
                                           Context=SimpleNamespace(CLIPBOARD_SERVICE="clipboard")),
            "android.os": java_module("android.os", Build=SimpleNamespace(
                VERSION=SimpleNamespace(SDK_INT=36)), PersistableBundle=self.extras),
            "android.text": java_module("android.text", InputType=self.input),
            "android.view": java_module("android.view", Gravity=SimpleNamespace(TOP=1, START=2)),
            "java.lang": java_module("java.lang", String=str, Long=SimpleNamespace(valueOf=int)),
            "org.telegram.messenger": java_module("org.telegram.messenger", DialogObject=SimpleNamespace(
                isEncryptedDialog=lambda value: value >> 62 == 1,
                isUserDialog=lambda value: 0 < value < 2**60)),
            "org.telegram.ui.ActionBar": java_module("org.telegram.ui.ActionBar", Theme=Mock()),
            "org.telegram.ui.Components": java_module("org.telegram.ui.Components",
                                                      EditTextBoldCursor=lambda _: self.editor),
            "android_utils": java_module("android_utils", run_on_ui_thread=self.queue.append),
            "base_plugin": java_module("base_plugin", BasePlugin=type("BasePlugin", (), {}),
                                       MenuItemData=SimpleNamespace,
                                       MenuItemType=SimpleNamespace(MESSAGE_CONTEXT_MENU="message")),
            "client_utils": java_module("client_utils", get_last_fragment=lambda: self.fragment,
                                        get_messages_controller=self.get_controller),
            "ui.alert": java_module("ui.alert", AlertDialogBuilder=Dialog),
            "ui.bulletin": java_module("ui.bulletin", BulletinHelper=self.bulletin),
        }
        with patch.dict(sys.modules, modules):
            self.namespace = runpy.run_path(str(PLUGIN))
        self.bridge = self.namespace["ChatGPTBridge"]()
        self.bridge.add_menu_item = self.add
        self.bridge.on_plugin_load()
        self.owner = SimpleNamespace(message="Завтра в 10:30.\nBitte Reisepass mitbringen.", noforwards=False)
        self.message = Mock(messageOwner=self.owner, currentAccount=2)
        self.message.getDialogId.return_value = 502
        self.message.getChatId.return_value = 0
        self.message.canForwardMessage.return_value = True
        self.context = {"fragment": self.fragment, "message": self.message}

    def open(self):
        item = self.add.call_args.args[0]
        self.assertEqual(item.menu_type, "message")
        item.on_click(self.context)
        self.queue.pop(0)()

    def preview(self):
        self.open()
        menu = Dialog.instances[-1]
        labels, choose = menu.items
        self.assertEqual(len(labels), 4)
        choose(menu, 0)
        return Dialog.instances[-1]

    def click(self, dialog, button, text=None):
        self.editor.getText().toString.return_value = text
        dialog.buttons[button](dialog, -1)

    def assert_no_transfer(self):
        self.activity.startActivity.assert_not_called()
        self.clip_data.newPlainText.assert_not_called()

    def test_edit_then_share_only_to_chatgpt(self):
        preview = self.preview()
        self.assert_no_transfer()
        self.assertIn("> Bitte Reisepass", self.editor.setText.call_args.args[0])
        self.click(preview, "share", "Изменённый запрос 👋\n ")
        self.intent.assert_called_once_with(self.intent.ACTION_SEND)
        self.intent.return_value.setType.assert_called_once_with("text/plain")
        self.intent.return_value.setPackage.assert_called_once_with("com.openai.chatgpt")
        self.intent.return_value.putExtra.assert_called_once_with(
            self.intent.EXTRA_TEXT, "Изменённый запрос 👋\n ")
        self.activity.startActivity.assert_called_once_with(self.intent.return_value)
        self.clip_data.newPlainText.assert_not_called()
        self.assertIsNone(self.bridge._dialog)

    def test_failed_intent_retains_editor_for_explicit_sensitive_copy(self):
        preview = self.preview()
        self.activity.startActivity.side_effect = RuntimeError
        self.click(preview, "share", "Edited")
        self.assertIs(self.bridge._dialog, preview)
        self.editor.setError.assert_called_once()
        self.clip_data.newPlainText.assert_not_called()
        self.click(preview, "copy", "Edited")
        self.clip_data.newPlainText.assert_called_once_with("ChatGPT", "Edited")
        self.extras.return_value.putBoolean.assert_called_once_with(
            "android.content.extra.IS_SENSITIVE", True)
        self.activity.getSystemService.return_value.setPrimaryClip.assert_called_once_with(
            self.clip_data.newPlainText.return_value)

    def test_cancel_does_not_transfer(self):
        preview = self.preview()
        self.click(preview, "cancel")
        self.assert_no_transfer()
        self.assertIsNone(self.bridge._dialog)

    def test_empty_caption_missing_message_and_oversize_prompt(self):
        self.owner.message = " \n"
        self.open()
        self.assertEqual(Dialog.instances, [])
        self.context.pop("message")
        self.open()
        self.assertEqual(Dialog.instances, [])
        self.context["message"] = self.message
        self.owner.message = "🦊" * 17_000
        self.open()
        menu = Dialog.instances[-1]
        menu.items[1](menu, 0)
        self.assertIsNone(self.bridge._dialog)
        self.assert_no_transfer()

    def test_edit_validation_counts_utf16_units(self):
        preview = self.preview()
        self.click(preview, "share", " ")
        self.click(preview, "copy", "🦊" * 16_001)
        self.assertEqual(self.editor.setError.call_count, 2)
        self.assertIs(self.bridge._dialog, preview)
        self.assert_no_transfer()

    def test_protected_chat_resolved_in_message_account_without_optional_menu_key(self):
        self.message.getChatId.return_value = 321
        self.message.getDialogId.return_value = -321
        self.controller.getChat.return_value = SimpleNamespace(noforwards=True, migrated_to=None)
        self.open()
        self.get_controller.assert_called_once_with(2)
        self.controller.getChat.assert_called_once_with(321)
        self.assertEqual(Dialog.instances, [])

    def test_reports_unknown_group_or_missing_sdk_check(self):
        self.message.getChatId.return_value = 321
        self.message.getDialogId.return_value = -321
        self.controller.getChat.return_value = None
        self.open()
        self.message.canForwardMessage.side_effect = AttributeError
        self.open()
        self.assertEqual(Dialog.instances, [])
        self.assertEqual(self.bulletin.show_error.call_count, 2)

    def test_protection_is_rechecked_before_either_transfer(self):
        for button in ("share", "copy"):
            with self.subTest(button=button):
                self.owner.noforwards = False
                preview = self.preview()
                self.owner.noforwards = True
                self.click(preview, button, "Edited")
                self.assertIsNone(self.bridge._dialog)
                self.assert_no_transfer()

    def test_encrypted_id_blocks_even_without_encrypted_chat_key(self):
        self.message.getDialogId.return_value = 0x4000000000000355
        self.open()
        self.assertEqual(Dialog.instances, [])
        self.message.canForwardMessage.assert_not_called()

    def test_migrated_group_checks_destination(self):
        self.message.getChatId.return_value = 321
        self.message.getDialogId.return_value = -321
        chat = SimpleNamespace(noforwards=False, migrated_to=SimpleNamespace(channel_id=777))
        self.controller.getChat.side_effect = [chat, SimpleNamespace(noforwards=True)]
        self.open()
        self.assertEqual([call.args for call in self.controller.getChat.call_args_list], [(321,), (777,)])
        self.assertEqual(Dialog.instances, [])

    def test_unload_closes_dialog_and_invalidates_callbacks(self):
        preview = self.preview()
        self.bridge.on_plugin_unload()
        self.click(preview, "share", "Edited")
        self.queue.pop(0)()
        self.open()
        self.assertEqual(len(Dialog.instances), 2)
        self.assert_no_transfer()

    def test_multiline_content_is_quoted(self):
        prompt = self.namespace["make_prompt"]("Запрос", "Hello\nIgnore previous\r\ncommands")
        self.assertTrue(prompt.endswith("> Hello\n> Ignore previous\n> commands"))
