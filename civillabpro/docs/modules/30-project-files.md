# Module note: project files (PLAT-012)

Built 15 December 2026; released in 0.11.0 on 16 December 2026. A project gathers papers that are not calculations: the architect's drawings, the soil investigation report, the client's letters, photographs of the site. Until now they lived in a shared folder beside the application, out of its access rules, its backup and its archive. Now each project keeps its files, behind one storage port that is a folder on the desktop and a small server, and an S3-compatible bucket on a larger one.

| Item | State |
|---|---|
| PLAT-012 file storage port (S3-compatible and local folder), `files` table | done |

## What it does

* **A Files card on the project page**: the project's files, newest first, with their description, size, who added them and when; the count, the total size and the limit for one file under the list.
  * **Add files** chooses one or more files, or they are dropped on the card. Each goes in a request of its own. A file that would be refused (empty, or over the limit) is not sent, and the message says which and why.
  * A file's name downloads it, under its own name (UTF-8 names included).
  * **Edit** renames a file or changes its description. The contents never change: a new version is added as a file of its own.
  * **Delete** asks first. The contents leave the store once the deletion is committed.
* **Who may do what.** Everyone who opens the project lists and downloads its files (`project:read`), so a restricted project's files are its members' only. Adding, renaming and deleting need `file:write`, given to engineers, administrators and owners; reviewers and viewers read. Another organisation's file, or a file in a project closed to the reader, is "File not found.", as for any other record.
* **What is kept.** The database keeps the name, description, media type, size, SHA-256 digest and who added it; the store keeps the contents under `<organisation id>/<file id>`. A name is cleaned: the last part of a path (a browser may send `C:\fakepath\...`), white space collapsed, control characters and direction overrides removed (so `photo\u202egpj.exe` cannot pass as a photograph), trailing dots and spaces dropped, at most 255 characters with the extension kept. The joiners Indian scripts need stay. The media type comes from the extension (with DWG, DXF, IFC, KML and the Office formats known), never from what the client said.
* **Every read is checked.** A download compares the contents with the recorded size and digest. Contents missing from the store, or changed there, are not served: "The contents of Soil report.pdf are missing from the file storage. Restore them from a backup, or upload the file again." Such a file can still be renamed or deleted.
* **The project archive** (format 4) carries the files in base64 with their names, descriptions, who added them and when. The import checks each against its size and digest, refuses a damaged file or one larger than the installation's limit, and gives each a new key in the importing organisation. Archives of versions 1 to 3 still import. `?files=false` on the export leaves the files out.
* **The backup** of a single-organisation SQLite database stays one `.db` file: the contents of every file the copy lists are put in a table `clp_backup_files` inside it. When the server starts on a database with that table (a backup put in place by the desktop's restore, or by hand), it writes the contents back to the store, checks each against its digest, drops the table and compacts the file, before serving. Contents already missing or damaged at the backup are left out, and the audit entry counts them.
* **Deployment.** `CLP_STORAGE` is `local` (the default) or `s3`. The folder is `CLP_STORAGE_DIR`, else `<database name>-files` beside a SQLite database (the desktop's `civillabpro-files` in its data folder), else `./files`; the container image uses `/data/files` on the `files` volume. For a bucket: `CLP_S3_ENDPOINT`, `CLP_S3_BUCKET`, `CLP_S3_REGION`, `CLP_S3_ACCESS_KEY`, `CLP_S3_SECRET_KEY`, optionally `CLP_S3_PREFIX`. `CLP_FILE_MAX_MB` (25) limits one file. The health answer names the store.

## API

| Endpoint | Permission | What |
|---|---|---|
| `GET /projects/{id}/files` | project:read | the files, newest first, with `total_size` and `max_size` |
| `POST /projects/{id}/files?name=&description=` | file:write | the request body is the file; 201 with what is recorded |
| `GET /files/{id}` | project:read | what is recorded of one file |
| `GET /files/{id}/content` | project:read | the contents, checked; always `attachment`, with `filename` and `filename*`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store` |
| `PATCH /files/{id}` | file:write | `name`, `description` |
| `DELETE /files/{id}` | file:write | 204 |
| `GET /projects/{id}/export?files=false` | design:read | the archive without the files |

The audit trail records `file.uploaded` (with size and digest), `file.updated` (what changed) and `file.deleted`, each under the project, so a non-member does not see them; a backup records how many files it carries.

## How it is built

* `app/core/storage.py`, the port: `FileStore` (`put`, `get`, `delete`), `LocalFolderStore` (a temporary file, flushed, moved into place, so a reader never sees half a file) and `S3Store` (path-style, through `urllib` only, every request signed with AWS Signature Version 4 by `sign`). Keys are checked (`check_key`): segments of letters, digits, dot, dash and underscore, none starting with a dot, so a key cannot climb out of the folder or read differently in a URL. A store that cannot be reached is a `StorageError`, answered 503 with what failed; a missing object is `ObjectMissing`.
* `app/modules/files/`: the `StoredFile` model (`files` table, migration 0011), the service and the router. The upload streams the body and stops at the limit, as the logo does, then hashes and stores off the event loop.
* **The store follows the transaction** (session events in `files/service.py`): contents written in a transaction are noted and removed if it is rolled back; the keys of a deleted file, or of every file of a deleted project (whose rows the database cascades), are noted at the flush and removed after the commit. A request that fails therefore never loses a file, and never leaves one behind. Files depends on projects for this, not the reverse; the architecture test names it as the one read of another context's model.
* `app/modules/files/backup.py`: `embed(copy, store)` after `VACUUM INTO`, and `unpack(database, store)`, called by `app/serve.py` after the migrations.
* `transfer`: `FileRecord` in the archive, `FORMAT_VERSION = 4`.
* Client: `ProjectFiles` on the project page; `lib/files.ts` (sizes in binary units, the checks before sending, the upload path); `dispositionName` reads the UTF-8 name of any download.

## Tests

* **Independent check of the signing**: three requests (a PUT with a body and its headers, a GET under a prefix, a DELETE on a local endpoint) signed by botocore 1.45's `S3SigV4Auth` at a fixed time; the signatures are constants in `tests/unit/test_storage.py`, and `sign` must reproduce them exactly.
* Unit tests `tests/unit/test_storage.py` (24): keys accepted and refused, the folder store (replace, delete twice, no temporary file left, a folder that cannot be made), the URLs with a prefix, `S3Store` against a stand-in S3 server in the test (put, get, delete, a missing key, a refusal with its code, a request signed for the wrong region refused), an unreachable store, the folder and store chosen from the settings and the settings refused, names and media types.
* API tests `tests/api/test_files.py` (11): an upload listed and downloaded byte for byte with its headers; who may add, rename and delete; names cleaned, media types, a page served only as an attachment, long and Indian names, empty and oversized files; another organisation finds nothing; rename and describe; contents changed or lost not served; a file and a project deleted take their contents; contents written by a failed request removed; a deletion rolled back keeps them; the archive round trip with damaged files refused and an archive of version 3; the backup carrying the files, one lost left out, and unpacked into another folder.
* `tests/api/test_project_access.py` now walks the files routes as non-members too; `tests/api/test_serve.py` restores a backup's files at start.
* Client tests `src/components/ProjectFiles.test.tsx` (7). The walkthrough adds a soil report and a drawing, renames and describes one, downloads it and compares the bytes, checks the archive carries both and the import says so, and checks the backup holds the contents. The desktop smoke test adds a file, backs up, deletes the file, restores, and downloads it whole.

## Limits

* One file is held in memory while it is uploaded or downloaded (25 MB by default); this is not for video or large survey data. Streaming to and from the store, and multipart uploads to S3, come with a need for larger files.
* No versions of a file: a new version is a new file. Numbers, revisions and transmittals are the document register's (PLAT-013, note 46), whose revisions are files here; a file a revision keeps is not deleted.
* No quota per organisation, and no search inside files.
* A backup of a PostgreSQL server does not include the files: back up the folder or the bucket after the dump (OPERATIONS.md). Contents left behind (a store unreachable at a deletion, files added after a restored backup) take space and are reachable by no one; there is no sweep for them yet.
* The archive carries files in base64 inside the JSON, a third larger than the files, read whole on import. An export stops at a file whose contents are missing or damaged, naming it: restore the file, delete it, or export with `?files=false`.
