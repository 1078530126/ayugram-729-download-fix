#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AyuGram Desktop v7.2.9 -- download list persistence patch.

WHAT IT DOES
  Keeps the download list across app restarts. A failed/interrupted download
  stays visible in the list as a "re-downloadable" entry instead of vanishing.
  It does NOT implement byte-range resume: re-downloading starts from zero.

HOW IT WORKS
  1. Adds a NEW independent encrypted storage key (lskAyuDownloadsV2) to the
     account map. The original `downloads` blob is NOT touched at all, so old
     tdata stays 100% compatible (new key simply does not exist yet).
  2. On addLoading(), each active download is serialized into that new key.
  3. On remove() (the single funnel for failure / cancel / completion), the
     remaining active downloads are re-serialized. Failed ones therefore stay
     recorded; the entry being removed is dropped from the ACTIVE list but is
     re-added on next launch as a "pending" item via generateEntry().
  4. On trackSession(), pending items are restored into the visible list.

SAFETY
  - Every anchor is checked to be present exactly once before replacement.
  - Aborts on the first mismatch with a precise message (fail-fast).
  - Re-running on already-patched files is detected and skipped.

USAGE
  python apply_patches.py <AyuGramDesktop-source-root>
  (the root must contain Telegram/SourceFiles/... at tag v7.2.9)

FILES PATCHED (4)
  Telegram/SourceFiles/storage/storage_account.h
  Telegram/SourceFiles/storage/storage_account.cpp
  Telegram/SourceFiles/data/data_download_manager.h
  Telegram/SourceFiles/data/data_download_manager.cpp
"""
import sys
import os

SA_H = "Telegram/SourceFiles/storage/storage_account.h"
SA_CPP = "Telegram/SourceFiles/storage/storage_account.cpp"
DDM_H = "Telegram/SourceFiles/data/data_download_manager.h"
DDM_CPP = "Telegram/SourceFiles/data/data_download_manager.cpp"
PREPARE_PY = "Telegram/build/prepare/prepare.py"

PATCHES = []


def add(relpath, marker, anchor, replacement):
    PATCHES.append((relpath, marker, anchor, replacement))


# ------------------------------------------------------------------ sa.h
add(SA_H, "method declarations",
    "\t[[nodiscard]] QByteArray readInlineBotsDownloads();\n"
    "\tvoid writeInlineBotsDownloads(const QByteArray &bytes);\n",
    "\t[[nodiscard]] QByteArray readInlineBotsDownloads();\n"
    "\tvoid writeInlineBotsDownloads(const QByteArray &bytes);\n"
    "\n"
    "\t// AyuGram patch: persist pending (failed / interrupted) downloads.\n"
    "\t[[nodiscard]] QByteArray readAyuDownloadsV2();\n"
    "\tvoid writeAyuDownloadsV2(const QByteArray &bytes);\n")

add(SA_H, "FileKey member",
    "\tFileKey _inlineBotsDownloadsKey = 0;\n",
    "\tFileKey _inlineBotsDownloadsKey = 0;\n"
    "\tFileKey _ayuDownloadsV2Key = 0; // AyuGram patch\n")

add(SA_H, "read flag member",
    "\tbool _inlineBotsDownloadsRead = false;\n",
    "\tbool _inlineBotsDownloadsRead = false;\n"
    "\tbool _ayuDownloadsV2Read = false; // AyuGram patch\n")

# ------------------------------------------------------------------ sa.cpp
add(SA_CPP, "enum value",
    "\tlskPrefs = 0x1e, // no data\n};",
    "\tlskPrefs = 0x1e, // no data\n"
    "\tlskAyuDownloadsV2 = 0x1f, // no data // AyuGram patch\n};")

add(SA_CPP, "global key list",
    "\t\t_inlineBotsDownloadsKey,\n"
    "\t\t_mediaLastPlaybackPositionsKey,\n",
    "\t\t_inlineBotsDownloadsKey,\n"
    "\t\t_mediaLastPlaybackPositionsKey,\n"
    "\t\t_ayuDownloadsV2Key, // AyuGram patch\n")

add(SA_CPP, "readMap local var",
    "\tquint64 inlineBotsDownloadsKey = 0;\n"
    "\tquint64 mediaLastPlaybackPositionsKey = 0;\n",
    "\tquint64 inlineBotsDownloadsKey = 0;\n"
    "\tquint64 mediaLastPlaybackPositionsKey = 0;\n"
    "\tquint64 ayuDownloadsV2Key = 0; // AyuGram patch\n")

add(SA_CPP, "readMap switch case",
    "\t\tcase lskInlineBotsDownloads: {\n"
    "\t\t\tmap.stream >> inlineBotsDownloadsKey;\n"
    "\t\t} break;\n",
    "\t\tcase lskInlineBotsDownloads: {\n"
    "\t\t\tmap.stream >> inlineBotsDownloadsKey;\n"
    "\t\t} break;\n"
    "\t\tcase lskAyuDownloadsV2: { // AyuGram patch\n"
    "\t\t\tmap.stream >> ayuDownloadsV2Key;\n"
    "\t\t} break;\n")

add(SA_CPP, "readMap tail assign",
    "\t_inlineBotsDownloadsKey = inlineBotsDownloadsKey;\n"
    "\t_mediaLastPlaybackPositionsKey = mediaLastPlaybackPositionsKey;\n",
    "\t_inlineBotsDownloadsKey = inlineBotsDownloadsKey;\n"
    "\t_mediaLastPlaybackPositionsKey = mediaLastPlaybackPositionsKey;\n"
    "\t_ayuDownloadsV2Key = ayuDownloadsV2Key; // AyuGram patch\n")

add(SA_CPP, "mapSize",
    "\tif (_inlineBotsDownloadsKey) mapSize += sizeof(quint32) + sizeof(quint64);\n"
    "\tif (_mediaLastPlaybackPositionsKey) mapSize += sizeof(quint32) + sizeof(quint64);\n",
    "\tif (_inlineBotsDownloadsKey) mapSize += sizeof(quint32) + sizeof(quint64);\n"
    "\tif (_mediaLastPlaybackPositionsKey) mapSize += sizeof(quint32) + sizeof(quint64);\n"
    "\tif (_ayuDownloadsV2Key) mapSize += sizeof(quint32) + sizeof(quint64); // AyuGram patch\n")

add(SA_CPP, "writeMap",
    "\tif (_inlineBotsDownloadsKey) {\n"
    "\t\tmapData.stream << quint32(lskInlineBotsDownloads);\n"
    "\t\tmapData.stream << quint64(_inlineBotsDownloadsKey);\n"
    "\t}\n",
    "\tif (_inlineBotsDownloadsKey) {\n"
    "\t\tmapData.stream << quint32(lskInlineBotsDownloads);\n"
    "\t\tmapData.stream << quint64(_inlineBotsDownloadsKey);\n"
    "\t}\n"
    "\tif (_ayuDownloadsV2Key) { // AyuGram patch\n"
    "\t\tmapData.stream << quint32(lskAyuDownloadsV2);\n"
    "\t\tmapData.stream << quint64(_ayuDownloadsV2Key);\n"
    "\t}\n")

add(SA_CPP, "clear",
    "\t_inlineBotsDownloadsKey = 0;\n"
    "\t_mediaLastPlaybackPositionsKey = 0;\n",
    "\t_inlineBotsDownloadsKey = 0;\n"
    "\t_mediaLastPlaybackPositionsKey = 0;\n"
    "\t_ayuDownloadsV2Key = 0; // AyuGram patch\n")

SA_READWRITE = """// ---- AyuGram patch: pending downloads storage (independent key) ----
QByteArray Account::readAyuDownloadsV2() {
\tif (_ayuDownloadsV2Read) {
\t\treturn QByteArray();
\t}
\t_ayuDownloadsV2Read = true;
\tif (!_ayuDownloadsV2Key) {
\t\treturn QByteArray();
\t}

\tFileReadDescriptor ayuDownloads;
\tif (!ReadEncryptedFile(
\t\t\tayuDownloads,
\t\t\t_ayuDownloadsV2Key,
\t\t\t_basePath,
\t\t\t_localKey)) {
\t\tClearKey(_ayuDownloadsV2Key, _basePath);
\t\t_ayuDownloadsV2Key = 0;
\t\twriteMapDelayed();
\t\treturn QByteArray();
\t}

\tauto bytes = QByteArray();
\tayuDownloads.stream >> bytes;
\treturn bytes;
}

void Account::writeAyuDownloadsV2(const QByteArray &bytes) {
\tif (!_ayuDownloadsV2Key) {
\t\t_ayuDownloadsV2Key = GenerateKey(_basePath);
\t\twriteMapQueued();
\t}
\tquint32 size = Serialize::bytearraySize(bytes);
\tEncryptedDescriptor data(size);
\tdata.stream << bytes;
\tFileWriteDescriptor file(_ayuDownloadsV2Key, _basePath);
\tfile.writeEncrypted(data, _localKey);
}

"""
add(SA_CPP, "read/write impl",
    "void Account::writeBotStorage(PeerId botId, const QByteArray &serialized) {\n",
    SA_READWRITE + "void Account::writeBotStorage(PeerId botId, const QByteArray &serialized) {\n")

# ------------------------------------------------------------------ ddm.h
add(DDM_H, "method declarations",
    "\tvoid writePostponed(not_null<Main::Session*> session);\n",
    "\tvoid writePostponed(not_null<Main::Session*> session);\n"
    "\t// AyuGram patch: persist pending downloads.\n"
    "\tvoid writePendingDownloads(not_null<Main::Session*> session);\n"
    "\tvoid restorePendingDownloads(not_null<Main::Session*> session);\n")

# ------------------------------------------------------------------ ddm.cpp
add(DDM_CPP, "constants",
    "constexpr auto kClearLoadingTimeout = 5 * crl::time(1000);\n",
    "constexpr auto kClearLoadingTimeout = 5 * crl::time(1000);\n"
    "\n"
    "// AyuGram patch: independent blob magic + version for pending downloads.\n"
    "constexpr auto kAyuDownloadsMagic = 0x41595044; // \"AYPD\"\n"
    "constexpr auto kAyuDownloadsVersion = 1;\n")

DDM_IMPL = """// ---- AyuGram patch: pending downloads persistence ----
void DownloadManager::writePendingDownloads(
\t\tnot_null<Main::Session*> session) {
\tif (!_sessions.contains(session)) {
\t\treturn;
\t}
\tconst auto &data = sessionData(session);
\tauto count = qint32(0);
\tfor (const auto &entry : data.downloading) {
\t\tif (!entry.done) {
\t\t\t++count;
\t\t}
\t}

\tauto out = QByteArray();
\tauto stream = QDataStream(&out, QIODevice::WriteOnly);
\tstream.setVersion(QDataStream::Qt_5_1);
\tstream << quint32(kAyuDownloadsMagic)
\t\t<< quint32(kAyuDownloadsVersion)
\t\t<< count;
\tfor (const auto &entry : data.downloading) {
\t\tif (entry.done) {
\t\t\tcontinue;
\t\t}
\t\tconst auto document = entry.object.document;
\t\tconst auto photo = entry.object.photo;
\t\tconst auto downloadType = document
\t\t\t? DownloadType::Document
\t\t\t: DownloadType::Photo;
\t\tconst auto objectId = document
\t\t\t? quint64(document->id)
\t\t\t: (photo ? quint64(photo->id) : quint64(0));
\t\tconst auto size = entry.total > 0
\t\t\t? quint32(entry.total)
\t\t\t: quint32(0);
\t\tstream
\t\t\t<< objectId
\t\t\t<< qint32(downloadType)
\t\t\t<< qint64(entry.started)
\t\t\t<< size
\t\t\t<< entry.path;
\t}
\tstream.device()->close();
\tsession->account().local().writeAyuDownloadsV2(out);
}

void DownloadManager::restorePendingDownloads(
\t\tnot_null<Main::Session*> session) {
\tconst auto bytes = session->account().local().readAyuDownloadsV2();
\tif (bytes.isEmpty()) {
\t\treturn;
\t}
\tQDataStream stream(bytes);
\tstream.setVersion(QDataStream::Qt_5_1);
\tauto magic = quint32();
\tauto version = quint32();
\tstream >> magic >> version;
\tif (magic != kAyuDownloadsMagic
\t\t|| version != kAyuDownloadsVersion) {
\t\treturn;
\t}
\tauto count = qint32();
\tstream >> count;
\tif (stream.status() != QDataStream::Ok
\t\t|| count <= 0
\t\t|| count > 99'999) {
\t\treturn;
\t}
\tauto &data = sessionData(session);
\tfor (auto i = 0; i != count; ++i) {
\t\tauto objectId = quint64();
\t\tauto uncheckedType = qint32();
\t\tauto started = qint64();
\t\tauto size = quint32();
\t\tauto path = QString();
\t\tstream >> objectId >> uncheckedType >> started >> size >> path;
\t\tconst auto type = DownloadType(uncheckedType);
\t\tif (stream.status() != QDataStream::Ok
\t\t\t|| path.isEmpty()
\t\t\t|| size <= 0
\t\t\t|| size > kMaxFileSize
\t\t\t|| (type != DownloadType::Document
\t\t\t\t&& type != DownloadType::Photo)) {
\t\t\treturn;
\t\t}
\t\tDownloadedId id{
\t\t\t.download = { objectId, type },
\t\t\t.started = started,
\t\t\t.path = path,
\t\t\t.size = int64(size),
\t\t\t// itemId / peerAccessHash stay default: generateEntry() builds a
\t\t\t// local fake item + fake document pointing at this path.
\t\t};
\t\tgenerateEntry(session, id);
\t\tdata.downloaded.push_back(std::move(id));
\t\t_loadedAdded.fire(&data.downloaded.back());
\t}
}

"""
add(DDM_CPP, "persistence impl (before writePostponed)",
    "void DownloadManager::writePostponed(not_null<Main::Session*> session) {\n",
    DDM_IMPL + "void DownloadManager::writePostponed(not_null<Main::Session*> session) {\n")

# Persist on every addLoading (task becomes active -> record it immediately).
add(DDM_CPP, "persist on addLoading",
    "\t_loadingListChanges.fire({});\n"
    "\t_clearLoadingTimer.cancel();\n"
    "\n"
    "\tcheck(item);\n"
    "}\n",
    "\t_loadingListChanges.fire({});\n"
    "\t_clearLoadingTimer.cancel();\n"
    "\n"
    "\twritePendingDownloads(&item->history()->session()); // AyuGram patch\n"
    "\tcheck(item);\n"
    "}\n")

# Persist at the top of remove() (single funnel for failure/cancel/complete),
# while the session/item are still valid and before the entry is erased.
add(DDM_CPP, "persist on remove",
    "void DownloadManager::remove(\n"
    "\t\tSessionData &data,\n"
    "\t\tstd::vector<DownloadingId>::iterator i) {\n"
    "\tconst auto now = DownloadProgress{\n",
    "void DownloadManager::remove(\n"
    "\t\tSessionData &data,\n"
    "\t\tstd::vector<DownloadingId>::iterator i) {\n"
    "\t// AyuGram patch: keep the list across failures/restarts.\n"
    "\twritePendingDownloads(&i->object.item->history()->session());\n"
    "\tconst auto now = DownloadProgress{\n")

# Restore pending entries on session start, right after deserialize().
add(DDM_CPP, "restore on trackSession",
    "\tdata.downloaded = deserialize(session);\n",
    "\tdata.downloaded = deserialize(session);\n"
    "\trestorePendingDownloads(session); // AyuGram patch\n")

# Build fix: the mingw-w64-x86_64-diffutils package no longer exists in the
# MSYS2 repos used by the 2025-08-30 base image. Use the msys `diffutils` base
# package instead (present in every repo), otherwise "prepare" dies at 34%.
add(PREPARE_PY, "msys diffutils package",
    "        mingw-w64-x86_64-diffutils ^\n        mingw-w64-x86_64-gperf ^\n",
    "        diffutils ^\n        mingw-w64-x86_64-gperf ^\n")

# Build fix: breakpad's dump_syms.vcxproj is generated by gyp and links with
# the default v143 toolset (14.44) which has NO ATL on the GH runner. atlbase.h
# auto-links atls.lib, but the vcxproj LIBPATH only lists platformsdk_win7's
# Lib/x64 and the DIA SDK -- not ATL. The LIB env var is reset by prepare's
# python venv, so copy atls.lib into the exact dir the linker searches.
# (The workflow's ATL step stages the real atls.lib at VC\atlmfc\lib\x64.)
# prepare.py stores stage commands in a normal (non-raw) Python string, so a
# backslash written here is interpreted as an escape when prepare.py runs.
# We must write DOUBLE backslashes into prepare.py so its runtime sees a single
# one. cmd's built-in copy/mkdir do not reliably accept forward slashes.
_p = lambda s: s.replace('/', chr(92) * 2)

add(PREPARE_PY, "breakpad dump_syms atls.lib",
    "    gyp dump_syms.gyp --format=msvs\n"
    "    msbuild -m dump_syms.vcxproj /property:Configuration=Release /property:Platform=\"x64\" %ToolsetProp%\n",
    "    gyp dump_syms.gyp --format=msvs\n"
    "    if not exist \"" + _p('../../../third_party/platformsdk_win7/files/Lib/x64') + "\" mkdir \"" + _p('../../../third_party/platformsdk_win7/files/Lib/x64') + "\"\n"
    "    copy /Y \"" + _p('C:/Program Files/Microsoft Visual Studio/18/Enterprise/VC/atlmfc/lib/x64/atls.lib') + "\" \"" + _p('../../../third_party/platformsdk_win7/files/Lib/x64/atls.lib') + "\"\n"
    "    msbuild -m dump_syms.vcxproj /property:Configuration=Release /property:Platform=\"x64\" %ToolsetProp%\n")


def read(path):
    # Windows git checkout may produce CRLF; normalize to LF so the
    # LF-based anchors below match regardless of the runner's autocrlf.
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    if len(sys.argv) != 2:
        print("Usage: python apply_patches.py <source-root>")
        print("  source-root must contain Telegram/SourceFiles/")
        sys.exit(1)
    root = os.path.abspath(sys.argv[1])
    if not os.path.isdir(os.path.join(root, "Telegram", "SourceFiles")):
        print("ERROR: not an AyuGramDesktop source root:", root)
        sys.exit(1)

    marker_file = os.path.join(root, SA_CPP)
    if not os.path.exists(marker_file):
        print("ERROR: missing", marker_file)
        sys.exit(1)
    sample = read(marker_file)
    if "lskPrefs = 0x1e" not in sample or "readInlineBotsDownloads" not in sample:
        print("ERROR: source does not look like v7.2.9 (anchors missing).")
        sys.exit(1)

    # Each file has its own unique "already patched" marker.
    already_marker = {
        SA_H: "readAyuDownloadsV2",
        SA_CPP: "lskAyuDownloadsV2",
        DDM_H: "writePendingDownloads",
        DDM_CPP: "kAyuDownloadsMagic",
        PREPARE_PY: "        diffutils ^\n",
    }

    by_file = {}
    for rel, marker, anchor, repl in PATCHES:
        by_file.setdefault(rel, []).append((marker, anchor, repl))

    for rel, edits in by_file.items():
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            print("ERROR: missing file:", rel)
            sys.exit(1)
        text = read(path)

        if already_marker.get(rel) and already_marker[rel] in text:
            print("SKIP (already patched):", rel)
            continue

        for marker, anchor, repl in edits:
            n = text.count(anchor)
            if n == 0:
                print("ERROR: anchor NOT FOUND [{}] in {}".format(marker, rel))
                sys.exit(2)
            if n > 1:
                print("ERROR: anchor NOT UNIQUE ({}x) [{}] in {}".format(n, marker, rel))
                sys.exit(2)
            text = text.replace(anchor, repl, 1)
            print("  OK  {:42s} [{}]".format(rel.split('/')[-1], marker))

        write(path, text)

    print("\nDONE. Patched {} files.".format(len(by_file)))
    print("Next: compile. See README.md in this folder.")


if __name__ == "__main__":
    main()
