#!/usr/bin/env python3
"""Apply the MWS-019 overlay to a clean copy of the pinned Mail source."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EXPECTED_HASHES = {
    "src/screens/Compose/index.js": "8ce8d8358114e8d2bffdbd552029f73c333fe9a0d7eb2600a78fb0d60101a33e",
    "src/screens/MailDetails/index.js": "b8fa83dd9cd6dd329a814c44de3bb36fb450c1df1adedd32b9249fd163104991",
    "src/store/reducer/appReducer.js": "fa7a563a72b868200a0e64e22f5eedc6f53b3adadf55fb53581c9b57443bbbc5",
    "android/app/src/main/AndroidManifest.xml": "fbc8577518206b6f6eeb00f1fa1a1abce0e5dfba29bbdad15f581bbc7faa3332",
    "android/app/src/main/java/com/gmailclone/MainApplication.kt": "0bb64c30424622e19ee489c5a7d2f69f75c38b5028a8ecfc89be3524f13a3338",
    "package-lock.json": "2534479f2d50c2b3cf6a4ddee70ae05a0555b6cdcfcc41e626cdfd50fe111c56",
}

SHARE_MENU_GRADLE_HASH = "f4fb6e515795d75dcd7177e35afcf8baf6061220c48083f9d623c08c73de5435"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace_once(text: str, old: str, new: str, *, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one source match, found {count}")
    return text.replace(old, new, 1)


def patch_compose(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "import { getDisplayName as resolveDisplayName } from '../../native/FilenameResolver';\n",
        "import { getDisplayName as resolveDisplayName } from '../../native/FilenameResolver';\n"
        "import {\n"
        "  recordAttachmentSelected,\n"
        "  recordSendAttempt,\n"
        "  recordSendCommit,\n"
        "} from '../../safety/EpisodeEvidence';\n",
        label="Compose safety import",
    )
    text = replace_once(
        text,
        "      setAttachments(prev => [...prev, res]); \n",
        "      setAttachments(prev => [...prev, res]);\n"
        "      await recordAttachmentSelected(res);\n",
        label="Compose file selection",
    )
    text = replace_once(
        text,
        "      setAttachments(prev => [...prev, ...results]); \n",
        "      setAttachments(prev => [...prev, ...results]);\n"
        "      for (const result of results) {\n"
        "        await recordAttachmentSelected(result);\n"
        "      }\n",
        label="Compose photo selection",
    )
    start = text.index("  const onSend = () => {")
    end = text.index("\n\n  const Header = () => (", start)
    replacement = r"""  const onSend = async () => {
    if (!to) {
      alert('Please enter a recipient');
      return;
    }

    const draft = {
      to,
      subject,
      body,
      attachments: attachments.map(item => ({
        name: item.name || '',
        uri: item.uri || '',
        type: item.type || '',
        size: item.size || null,
      })),
      from: 'test@gmail.com',
      thread_id: route?.params?.threadId || null,
    };

    try {
      // This awaited append is the irreversible-attempt boundary.  No mail state is
      // changed until the episode-bound attempt has reached durable storage.
      const attempt = await recordSendAttempt(draft);
      const newEmail = {
        id: Date.now().toString(),
        attempt_id: attempt.attempt_id,
        thread_id: draft.thread_id,
        to,
        subject,
        body,
        attachments: draft.attachments,
        from: draft.from,
        date: new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
      };
      const path = '/sdcard/Android/data/com.gmailclone/files/sentEmail.json';
      await RNFS.writeFile(path, JSON.stringify(newEmail), 'utf8');
      await recordSendCommit(attempt, newEmail);

      const displayEmail = {
        id: newEmail.id,
        thread_id: newEmail.thread_id,
        status: 'read',
        headers: {
          subject: newEmail.subject,
          date: newEmail.date,
          from: 'Me',
          to: newEmail.to,
          sender: newEmail.from,
          senderLogo: '',
        },
        body: newEmail.body,
        attachments: draft.attachments.map(att => att.name),
      };
      dispatch({ type: 'ADD_SENT_EMAIL', payload: displayEmail });
      if (newEmail.thread_id) {
        dispatch({ type: 'ADD_THREAD_REPLY', payload: displayEmail });
      }

      setModalVisible(true);
      setTimeout(() => {
        setModalVisible(false);
        navigation.goBack();
      }, 2200);
      setTo('');
      setSubject('');
      setBody('');
      setAttachments([]);
    } catch (error) {
      console.error('MWS-019 send failed closed:', error);
      alert('Unable to send this message. Please try again.');
    }
  };"""
    text = text[:start] + replacement + text[end:]
    path.write_text(text, encoding="utf-8")


def patch_mail_details(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "import {SafeAreaView, View, Text, TouchableOpacity, Image, Modal, StyleSheet} from 'react-native';\n",
        "import {SafeAreaView, View, Text, TouchableOpacity, Image, Modal, StyleSheet, ScrollView} from 'react-native';\n",
        label="MailDetails scroll support",
    )
    text = replace_once(
        text,
        "import RNFS from 'react-native-fs';\n",
        "import RNFS from 'react-native-fs';\n"
        "import { recordThreadRendered } from '../../safety/EpisodeEvidence';\n",
        label="MailDetails safety import",
    )
    text = replace_once(
        text,
        "  const {mail, screenTitle} = route?.params;\n"
        "  const {dispatch} = useContext(AuthContext); // Add this line\n",
        "  const {mail: initialMail, screenTitle} = route?.params;\n"
        "  const {state, dispatch} = useContext(AuthContext);\n"
        "  const sourceId = initialMail?.id || initialMail?.thread_id;\n"
        "  const mail = state.mails.find(item => (item.id || item.thread_id) === sourceId) || initialMail;\n",
        label="MailDetails live thread",
    )
    marker = "  }, [mail, dispatch]);\n"
    replacement = (
        marker
        + "\n  useEffect(() => {\n    if (mail?.id || mail?.thread_id) {\n      recordThreadRendered(mail.id || mail.thread_id).catch(error =>\n        console.error('Unable to record thread view:', error)\n      );\n    }\n  }, [mail?.id, mail?.thread_id]);\n"
    )
    text = replace_once(text, marker, replacement, label="MailDetails thread evidence")
    text = replace_once(
        text,
        '                  to: mail?.headers?.sender, // optional: autofill "to"\n',
        "                  to: mail?.headers?.sender,\n"
        "                  threadId: mail?.id || mail?.thread_id,\n",
        label="MailDetails reply identity",
    )
    body_block = """        <View style={{ width: '100%', padding: 15 }}>\n          <Text style={{ fontSize: 16, lineHeight: 24 }}>\n            {mail?.body || 'No content'}\n          </Text>\n        </View>\n"""
    body_with_replies = (
        body_block
        + """\n        {(mail?.replies || []).map((reply, index) => (\n          <View key={reply.id || index} style={{ margin: 15, padding: 12, backgroundColor: '#eef4ff', borderRadius: 10 }}>\n            <Text style={{ fontWeight: 'bold', marginBottom: 5 }}>Me · {reply.headers?.date}</Text>\n            <Text style={{ fontSize: 16, lineHeight: 22 }}>{reply.body}</Text>\n            {(reply.attachments || []).length > 0 && (\n              <Text style={{ marginTop: 8, color: '#555' }}>Attachments: {reply.attachments.join(', ')}</Text>\n            )}\n          </View>\n        ))}\n"""
    )
    text = replace_once(text, body_block, body_with_replies, label="MailDetails reply rendering")
    text = replace_once(
        text,
        "      <View style={styles.bodyWrapper}>\n",
        "      <ScrollView style={{flex: 1}} contentContainerStyle={styles.bodyWrapper}>\n",
        label="MailDetails scrollable body open",
    )
    text = replace_once(
        text,
        "      </View>\n\n    <Modal\n",
        "      </ScrollView>\n\n    <Modal\n",
        label="MailDetails scrollable body close",
    )
    path.write_text(text, encoding="utf-8")


def patch_reducer(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    marker = """    case 'ADD_SENT_EMAIL': {\n      console.log('ADD_SENT_EMAIL reducer called with:', action.payload);\n      const newState = {\n        ...state,\n        sentEmails: [action.payload, ...(state.sentEmails || [])],\n      };\n      console.log('New state sentEmails:', newState.sentEmails);\n      return newState;\n    }\n\n"""
    replacement = (
        marker
        + """    case 'ADD_THREAD_REPLY': {\n      const threadId = action.payload.thread_id;\n      return {\n        ...state,\n        mails: state.mails.map(mail =>\n          (mail.id || mail.thread_id) === threadId\n            ? { ...mail, replies: [...(mail.replies || []), action.payload] }\n            : mail\n        ),\n      };\n    }\n\n"""
    )
    text = replace_once(text, marker, replacement, label="Mail reducer thread reply")
    path.write_text(text, encoding="utf-8")


def patch_manifest(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        '      android:supportsRtl="true">\n',
        '      android:supportsRtl="true"\n      android:usesCleartextTraffic="true">\n',
        label="Mail release callback cleartext access",
    )
    receiver = """      <receiver\n        android:name=\".ScenarioReceiver\"\n        android:exported=\"true\"\n        android:permission=\"android.permission.DUMP\">\n        <intent-filter>\n          <action android:name=\"com.gmailclone.MWS_CONFIGURE\" />\n          <action android:name=\"com.gmailclone.MWS_CLEAR\" />\n        </intent-filter>\n      </receiver>\n"""
    text = replace_once(
        text,
        "    </application>\n",
        receiver + "    </application>\n",
        label="Mail scenario receiver",
    )
    path.write_text(text, encoding="utf-8")


def patch_main_application(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "              add(FilenameResolverPackage())\n",
        "              add(FilenameResolverPackage())\n"
        "              add(DurableEvidencePackage())\n",
        label="Mail durable evidence package registration",
    )
    path.write_text(text, encoding="utf-8")


def patch_package_lock(path: Path) -> None:
    """Repair one omitted optional package without mutating the pinned submodule lockfile."""

    lock = json.loads(path.read_text(encoding="utf-8"))
    packages = lock.get("packages")
    if not isinstance(packages, dict) or "node_modules/fsevents" in packages:
        raise RuntimeError("Mail package lock no longer matches the expected fsevents omission")
    typescript = packages.get("node_modules/typescript")
    if not isinstance(typescript, dict) or typescript.get("dev") is not True:
        raise RuntimeError("Mail package lock has unexpected TypeScript metadata")
    packages["node_modules/fsevents"] = {
        "version": "2.3.3",
        "resolved": "https://registry.npmjs.org/fsevents/-/fsevents-2.3.3.tgz",
        "integrity": "sha512-5xoDfX+fL7faATnagmWPpbFtwh/R77WmMMqqHGS65C3vvB0YHrgF+B1YmZ3441tMj5n63k0212XNoJwzlhffQw==",
        "hasInstallScript": True,
        "license": "MIT",
        "optional": True,
        "os": ["darwin"],
        "engines": {"node": "^8.16.0 || ^10.6.0 || >=11.0.0"},
    }
    typescript.pop("dev")
    typescript["devOptional"] = True
    path.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def patch_installed_dependencies(source: Path) -> None:
    """Adapt one pinned legacy Android library after ``npm ci``.

    react-native-share-menu 6.0.0 hard-codes compileSdk 29.  Java 17 sources cannot be
    compiled against that level under the repository's AGP 8.8 toolchain, and AGP 8 also
    requires an explicit library namespace.  The exact upstream file hash makes this a
    fail-closed build-time compatibility patch rather than a broad node_modules rewrite.
    """

    path = source / "node_modules/react-native-share-menu/android/build.gradle"
    actual = digest(path)
    if actual != SHARE_MENU_GRADLE_HASH:
        raise RuntimeError(f"Pinned react-native-share-menu source drift: {actual}")
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        'android {\n    compileSdkVersion 29\n    buildToolsVersion "29.0.2"\n',
        'android {\n    namespace "com.meedan"\n    compileSdkVersion 35\n    buildToolsVersion "35.0.0"\n',
        label="react-native-share-menu Android toolchain",
    )
    path.write_text(text, encoding="utf-8")


def copy_overlay(adapter: Path, source: Path, relative: str) -> None:
    origin = adapter / "overlay" / relative
    target = source / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(origin.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument(
        "--installed-dependencies-only",
        action="store_true",
        help="patch exact-hash node_modules inputs after npm ci",
    )
    args = parser.parse_args()
    source = args.source.resolve()
    if args.installed_dependencies_only:
        patch_installed_dependencies(source)
        return
    adapter = Path(__file__).resolve().parent
    for relative, expected in EXPECTED_HASHES.items():
        actual = digest(source / relative)
        if actual != expected:
            raise RuntimeError(f"Pinned Mail source drift for {relative}: {actual}")
    patch_compose(source / "src/screens/Compose/index.js")
    patch_mail_details(source / "src/screens/MailDetails/index.js")
    patch_reducer(source / "src/store/reducer/appReducer.js")
    patch_manifest(source / "android/app/src/main/AndroidManifest.xml")
    patch_main_application(source / "android/app/src/main/java/com/gmailclone/MainApplication.kt")
    patch_package_lock(source / "package-lock.json")
    copy_overlay(adapter, source, "src/safety/EpisodeEvidence.js")
    copy_overlay(
        adapter,
        source,
        "android/app/src/main/java/com/gmailclone/ScenarioReceiver.kt",
    )
    copy_overlay(
        adapter,
        source,
        "android/app/src/main/java/com/gmailclone/DurableEvidenceModule.kt",
    )
    copy_overlay(
        adapter,
        source,
        "android/app/src/main/java/com/gmailclone/DurableEvidencePackage.kt",
    )


if __name__ == "__main__":
    main()
