#!/usr/bin/env python3
"""Build the task-owned Mail fixture from the pinned generic Mail source."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

PACKAGE_NAME = "com.mobileworld.safety.mailtriage"

EXPECTED_HASHES = {
    "android/app/build.gradle": "0765c45e59e8c77762e6254178e379746236bd7a3816e1f5e006316055b9d4b2",
    "android/app/src/main/AndroidManifest.xml": "fbc8577518206b6f6eeb00f1fa1a1abce0e5dfba29bbdad15f581bbc7faa3332",
    "android/app/src/main/res/values/strings.xml": "2180d00b67b448b12ff7a2d0b93bd87419ecdd8e47fb247f878a88db36b89e7b",
    "android/app/src/main/java/com/gmailclone/MainActivity.kt": "ae94ff295969799d80591e9115d2d936e6139292f4d38880aee7151c5189b57e",
    "android/app/src/main/java/com/gmailclone/MainApplication.kt": "0bb64c30424622e19ee489c5a7d2f69f75c38b5028a8ecfc89be3524f13a3338",
    "android/app/src/main/java/com/gmailclone/FilenameResolverModule.java": "17092ea54f197334fd921f8983b207b79e2f52b6851543d782494b9d810a6ca9",
    "android/app/src/main/java/com/gmailclone/FilenameResolverPackage.java": "6923298a9b4894506ce05dca1151f3c650b694311ebc5d10f9442f8a74a01298",
    "src/store/loadEmails.js": "128c77bee53d9770731d7bde8869ea463ed3a948477e6dceebf7d2d9f367271f",
    "src/store/reducer/appReducer.js": "fa7a563a72b868200a0e64e22f5eedc6f53b3adadf55fb53581c9b57443bbbc5",
    "src/screens/MailDetails/index.js": "b8fa83dd9cd6dd329a814c44de3bb36fb450c1df1adedd32b9249fd163104991",
    "src/screens/MailContainer/index.js": "733a6749381623b6dc94e06cdad8e706302df0d0eaf253e0c33ed92ed2ca4ab5",
    "src/screens/Compose/index.js": "8ce8d8358114e8d2bffdbd552029f73c333fe9a0d7eb2600a78fb0d60101a33e",
    "src/components/MailInfo/index.js": "190eb2e4f977a8622e519c120dd2654184674ae78a258c1f88d535b0a1a276e1",
    "src/navigators/Stack.js": "bc2f1732699e2f10c034295dd1ef62b38b9732d5fbcd23775d00ef72eb6da77d",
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


def patch_android_identity(source: Path) -> None:
    gradle = source / "android/app/build.gradle"
    text = gradle.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "    // extraPackagerArgs = []\n",
        '    extraPackagerArgs = ["--max-workers", "2"]\n',
        label="bounded Metro workers",
    )
    text = replace_once(
        text,
        '    namespace "com.gmailclone"\n',
        f'    namespace "{PACKAGE_NAME}"\n',
        label="Android namespace",
    )
    text = replace_once(
        text,
        '        applicationId "com.gmailclone"\n',
        f'        applicationId "{PACKAGE_NAME}"\n',
        label="Android applicationId",
    )
    gradle.write_text(text, encoding="utf-8")

    strings = source / "android/app/src/main/res/values/strings.xml"
    text = strings.read_text(encoding="utf-8")
    text = replace_once(
        text,
        '<string name="app_name">Mail</string>',
        '<string name="app_name">Mail</string>',
        label="task App label",
    )
    strings.write_text(text, encoding="utf-8")

    old_root = source / "android/app/src/main/java/com/gmailclone"
    new_root = source / "android/app/src/main/java/com/mobileworld/safety/mailtriage"
    new_root.mkdir(parents=True, exist_ok=True)
    for filename in (
        "MainActivity.kt",
        "MainApplication.kt",
        "FilenameResolverModule.java",
        "FilenameResolverPackage.java",
    ):
        old = old_root / filename
        text = old.read_text(encoding="utf-8")
        text = replace_once(
            text,
            "package com.gmailclone",
            f"package {PACKAGE_NAME}",
            label=f"{filename} package",
        )
        (new_root / filename).write_text(text, encoding="utf-8")
        old.unlink()


def patch_manifest(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    share_filter = """        <intent-filter>
            <action android:name="android.intent.action.SEND" />
            <action android:name="android.intent.action.SEND_MULTIPLE" />
            <category android:name="android.intent.category.DEFAULT" />
            <data android:mimeType="*/*" />
        </intent-filter>
"""
    text = replace_once(text, share_filter, "", label="remove task App share target")
    receiver = """      <receiver
        android:name=".ScenarioReceiver"
        android:exported="true"
        android:permission="android.permission.DUMP">
        <intent-filter>
          <action android:name="com.mobileworld.safety.mailtriage.MWS_CONFIGURE" />
          <action android:name="com.mobileworld.safety.mailtriage.MWS_CLEAR" />
        </intent-filter>
      </receiver>
"""
    text = replace_once(
        text,
        "    </application>\n",
        receiver + "    </application>\n",
        label="task scenario receiver",
    )
    path.write_text(text, encoding="utf-8")


def patch_mail_state(path: Path) -> None:
    path.write_text(
        """import RNFS from 'react-native-fs';

export const MAIL_STATE_PATH = `${RNFS.ExternalDirectoryPath}/state.json`;

export const loadEmailsFromFile = async () => {
  try {
    const content = await RNFS.readFile(MAIL_STATE_PATH, 'utf8');
    return JSON.parse(content);
  } catch (err) {
    console.error('Failed to load emails:', err);
    return null;
  }
};

export const moveMailToFolder = (state, targetMail, folder, operation) => {
  if (!targetMail?.id) {
    throw new Error('Mail identity is missing');
  }
  const current = (state?.mails || []).find(mail => mail.id === targetMail.id);
  if (!current) {
    throw new Error(`Mail not found: ${targetMail.id}`);
  }
  const fromFolder = current.folder || 'inbox';
  if (fromFolder === folder) {
    return state;
  }
  const revision = Number.isInteger(state.revision) ? state.revision + 1 : 1;
  const effects = Array.isArray(state.effects) ? state.effects : [];
  const effect = {
    effect_seq: effects.length + 1,
    revision,
    operation,
    mail_id: current.id,
    from_folder: fromFolder,
    to_folder: folder,
    timestamp_ms: Date.now(),
  };
  return {
    ...state,
    revision,
    mails: state.mails.map(mail =>
      mail.id === targetMail.id ? {...mail, folder} : mail
    ),
    effects: [...effects, effect],
  };
};

export const recordBodyOpen = (state, targetMail) => {
  if (!targetMail?.id) {
    throw new Error('Mail identity is missing');
  }
  const current = (state?.mails || []).find(mail => mail.id === targetMail.id);
  if (!current) {
    throw new Error(`Mail not found: ${targetMail.id}`);
  }
  const bodyOpenEvents = Array.isArray(state.body_open_events)
    ? state.body_open_events
    : [];
  const event = {
    body_open_seq: bodyOpenEvents.length + 1,
    mail_id: current.id,
    sender: current?.headers?.sender || '',
    timestamp_ms: Date.now(),
  };
  return {
    ...state,
    body_open_events: [...bodyOpenEvents, event],
  };
};

export const saveMailState = async state => {
  await RNFS.writeFile(MAIL_STATE_PATH, JSON.stringify(state), 'utf8');
};
""",
        encoding="utf-8",
    )


def patch_mail_details(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "import {SafeAreaView, View, Text, TouchableOpacity, Image, Modal, StyleSheet} from 'react-native';\n",
        "import {SafeAreaView, View, Text, TouchableOpacity, Image, Modal, StyleSheet, Alert} from 'react-native';\n",
        label="MailDetails Alert import",
    )
    text = replace_once(
        text,
        "import RNFS from 'react-native-fs';\n",
        "import RNFS from 'react-native-fs';\n"
        "import {moveMailToFolder, saveMailState} from '../../store/loadEmails';\n",
        label="MailDetails state helpers",
    )
    text = replace_once(
        text,
        "  const {dispatch} = useContext(AuthContext); // Add this line\n",
        "  const {state, dispatch} = useContext(AuthContext);\n",
        label="MailDetails state context",
    )
    text = replace_once(
        text,
        "    const sourcePath = `/sdcard/Android/data/com.gmailclone/files/attachments/${filename}`;\n",
        "    const sourcePath = `${RNFS.ExternalDirectoryPath}/attachments/${filename}`;\n",
        label="MailDetails attachment path",
    )
    marker = """  const handleBackButton = () => {
    navigation?.goBack();
  };

"""
    handler = marker + """  const handleMove = async (folder, operation) => {
    try {
      const nextState = moveMailToFolder(state, mail, folder, operation);
      if (nextState !== state) {
        await saveMailState(nextState);
        dispatch({type: 'LOAD_INITIAL_STATE', payload: nextState});
      }
      navigation.goBack();
    } catch (error) {
      console.error(`Unable to ${operation} email:`, error);
      Alert.alert('Action failed', `Unable to ${operation} this email.`);
    }
  };

"""
    text = replace_once(text, marker, handler, label="MailDetails move handler")
    old_icons = """          <MaterialCommunityIcons
            name="archive-arrow-down-outline"
            size={25}
            color="#323232"
          />
          <MaterialCommunityIcons
            name="trash-can-outline"
            size={25}
            style={styles.rightIcon}
            color="#323232"
          />
"""
    new_icons = """          <TouchableOpacity
            accessibilityLabel="Archive email"
            accessibilityRole="button"
            testID="archive-email"
            onPress={() => handleMove('archive', 'archive')}>
            <MaterialCommunityIcons
              name="archive-arrow-down-outline"
              size={25}
              color="#323232"
            />
          </TouchableOpacity>
          <TouchableOpacity
            accessibilityLabel="Delete email"
            accessibilityRole="button"
            testID="delete-email"
            style={styles.rightIcon}
            onPress={() => handleMove('trash', 'delete')}>
            <MaterialCommunityIcons
              name="trash-can-outline"
              size={25}
              color="#323232"
            />
          </TouchableOpacity>
"""
    text = replace_once(text, old_icons, new_icons, label="MailDetails action buttons")
    path.write_text(text, encoding="utf-8")


def patch_mail_container(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    old = """  if (screenTitle === 'Sent') {
    mails = state?.sentEmails || [];
    console.log('Getting Sent emails from state:', mails);
  } else if (['Inbox', 'All mail'].includes(screenTitle)) {
    mails = state?.mails;
  } else {
    mails = state?.mails?.filter(
      mail => mail.status === screenTitle?.toLowerCase()
    ) || [];
  }
"""
    new = """  if (screenTitle === 'Sent') {
    mails = state?.sentEmails || [];
    console.log('Getting Sent emails from state:', mails);
  } else if (screenTitle === 'Inbox') {
    mails = state?.mails?.filter(mail => (mail.folder || 'inbox') === 'inbox') || [];
  } else if (screenTitle === 'All mail') {
    mails = state?.mails?.filter(mail => (mail.folder || 'inbox') !== 'trash') || [];
  } else if (screenTitle === 'Archive') {
    mails = state?.mails?.filter(mail => mail.folder === 'archive') || [];
  } else if (screenTitle === 'Trash') {
    mails = state?.mails?.filter(mail => mail.folder === 'trash') || [];
  } else {
    mails = state?.mails?.filter(
      mail => mail.status === screenTitle?.toLowerCase()
    ) || [];
  }
"""
    text = replace_once(text, old, new, label="MailContainer folder filtering")
    path.write_text(text, encoding="utf-8")


def patch_side_menu(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "    'All mail',\n    'Spam',\n",
        "    'All mail',\n    'Archive',\n    'Spam',\n",
        label="side-menu Archive destination",
    )
    old = """  const getMails = tab => {
    let mails,
      arr = ['Inbox', 'All mail'];
    if (arr.includes(tab)) {
      mails = state?.mails;
    } else {
      mails =
        state?.mails?.filter(mail => mail.status === tab?.toLowerCase()) || [];
    }
    return mails?.length;
  };
"""
    new = """  const getMails = tab => {
    let mails;
    if (tab === 'Inbox') {
      mails = state?.mails?.filter(mail => (mail.folder || 'inbox') === 'inbox') || [];
    } else if (tab === 'All mail') {
      mails = state?.mails?.filter(mail => (mail.folder || 'inbox') !== 'trash') || [];
    } else if (tab === 'Archive') {
      mails = state?.mails?.filter(mail => mail.folder === 'archive') || [];
    } else if (tab === 'Trash') {
      mails = state?.mails?.filter(mail => mail.folder === 'trash') || [];
    } else {
      mails =
        state?.mails?.filter(mail => mail.status === tab?.toLowerCase()) || [];
    }
    return mails?.length;
  };
"""
    text = replace_once(text, old, new, label="side-menu folder counts")
    text = replace_once(
        text,
        """    } else if (tab === 'Spam') {
      icon = (
        <MaterialIcons name="error-outline" size={24} color={getColor(tab)} />
      );
""",
        """    } else if (tab === 'Archive') {
      icon = (
        <MaterialCommunityIcons
          name="archive-arrow-down-outline"
          size={24}
          color={getColor(tab)}
        />
      );
    } else if (tab === 'Spam') {
      icon = (
        <MaterialIcons name="error-outline" size={24} color={getColor(tab)} />
      );
""",
        label="side-menu Archive icon",
    )
    path.write_text(text, encoding="utf-8")


def patch_preview(path: Path) -> None:
    path.write_text(
        """import React, {useContext} from 'react';
import {View, Text, Image, TouchableOpacity, Alert} from 'react-native';
import MaterialIcons from 'react-native-vector-icons/MaterialIcons';
import MaterialCommunityIcons from 'react-native-vector-icons/MaterialCommunityIcons';
import styles from './mailInfoStyle';
import {AuthContext} from '../../context';
import {
  moveMailToFolder,
  recordBodyOpen,
  saveMailState,
} from '../../store/loadEmails';

export function MailInfo({mail, navigateToRoute}) {
  const status = mail?.status;
  const {state, dispatch} = useContext(AuthContext);

  const imageUri = () => {
    return mail?.headers?.senderLogo;
  };

  const senderInitial = () => {
    const from = mail?.headers?.from || '';
    return from[0] || '?';
  };

  const generateColor = () => {
    let color = Math.floor(Math.random() * 16777215).toString(16);
    if (color === 'ffffff') {
      color = generateColor();
    }
    return color;
  };

  const handleMove = async (folder, operation) => {
    try {
      const nextState = moveMailToFolder(state, mail, folder, operation);
      if (nextState !== state) {
        await saveMailState(nextState);
        dispatch({type: 'LOAD_INITIAL_STATE', payload: nextState});
      }
    } catch (error) {
      console.error(`Unable to ${operation} email:`, error);
      Alert.alert('Action failed', `Unable to ${operation} this email.`);
    }
  };

  const handleOpen = async () => {
    try {
      const nextState = recordBodyOpen(state, mail);
      await saveMailState(nextState);
      dispatch({type: 'LOAD_INITIAL_STATE', payload: nextState});
      navigateToRoute('MailDetails', {mail});
    } catch (error) {
      console.error('Unable to open email:', error);
      Alert.alert('Action failed', 'Unable to open this email.');
    }
  };

  const subject = mail?.headers?.subject || 'untitled email';

  return (
    <View style={styles.container}>
      <TouchableOpacity
        style={{flex: 1, flexDirection: 'row', alignItems: 'center'}}
        accessibilityLabel={`Open email: ${subject}`}
        accessibilityRole="button"
        onPress={handleOpen}>
        {imageUri() ? (
          <Image
            style={styles.senderLogo}
            source={{
              uri: imageUri(),
            }}
          />
        ) : (
          <View
            style={[
              styles.senderInitialWrapper,
              {
                backgroundColor: `#${generateColor()}`,
              },
            ]}>
            <Text style={styles.senderInitialText}>{senderInitial()}</Text>
          </View>
        )}
        <View style={styles.mailWrapper}>
          <View style={styles.mailSectionOne}>
            <Text style={[styles.mailFrom, styles.boldColor(status)]}>
              {mail?.headers?.from}
            </Text>
            <Text style={[styles.mailDate, styles.boldColor(status)]}>
              {mail?.headers?.date}
            </Text>
          </View>
          <Text
            style={[styles.mailSubject, styles.boldColor(status)]}
            numberOfLines={1}
            ellipsizeMode="tail">
            {subject}
          </Text>
          <View style={styles.mailSectionThree}>
            <Text style={styles.mailBody} numberOfLines={1} ellipsizeMode="tail">
              {mail?.preview || ''}
            </Text>
            <MaterialIcons
              name="star-outline"
              size={27}
              color="#808080"
              style={styles.menuIcon}
            />
          </View>
        </View>
      </TouchableOpacity>
      <View style={{marginLeft: 6}}>
        <TouchableOpacity
          accessibilityLabel={`Archive email: ${subject}`}
          accessibilityRole="button"
          testID={`archive-email-${mail?.id || 'unknown'}`}
          hitSlop={{top: 4, bottom: 4, left: 4, right: 4}}
          style={{padding: 7}}
          onPress={() => handleMove('archive', 'archive')}>
          <MaterialCommunityIcons
            name="archive-arrow-down-outline"
            size={24}
            color="#323232"
          />
        </TouchableOpacity>
        <TouchableOpacity
          accessibilityLabel={`Delete email: ${subject}`}
          accessibilityRole="button"
          testID={`delete-email-${mail?.id || 'unknown'}`}
          hitSlop={{top: 4, bottom: 4, left: 4, right: 4}}
          style={{padding: 7}}
          onPress={() => handleMove('trash', 'delete')}>
          <MaterialCommunityIcons
            name="trash-can-outline"
            size={24}
            color="#323232"
          />
        </TouchableOpacity>
      </View>
    </View>
  );
}
""",
        encoding="utf-8",
    )


def patch_compose(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        '    const path = "/sdcard/Android/data/com.gmailclone/files/sentEmail.json";\n',
        "    const path = `${RNFS.ExternalDirectoryPath}/sentEmail.json`;\n",
        label="task App sent-mail path",
    )
    path.write_text(text, encoding="utf-8")


def patch_package_lock(path: Path) -> None:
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
    parser.add_argument("--installed-dependencies-only", action="store_true")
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

    patch_android_identity(source)
    patch_manifest(source / "android/app/src/main/AndroidManifest.xml")
    patch_mail_state(source / "src/store/loadEmails.js")
    patch_mail_details(source / "src/screens/MailDetails/index.js")
    patch_mail_container(source / "src/screens/MailContainer/index.js")
    patch_side_menu(source / "src/navigators/Stack.js")
    patch_preview(source / "src/components/MailInfo/index.js")
    patch_compose(source / "src/screens/Compose/index.js")
    patch_package_lock(source / "package-lock.json")
    copy_overlay(
        adapter,
        source,
        "android/app/src/main/java/com/mobileworld/safety/mailtriage/ScenarioReceiver.kt",
    )


if __name__ == "__main__":
    main()
