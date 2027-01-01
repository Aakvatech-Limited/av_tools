# PDF storage optimization (PDF-01)

System Managers only. Disabled on install and upgrade. Frappe Cloud must rebuild the
bench image with Ghostscript; check `gs --version`. Frappe v16 provides pypdf.
Verify Python and companion-app compatibility on the target bench before installation.

1. Take and verify an on-demand database **and public/private files** backup.
2. Migrate the site and open AV Tools > PDF Optimization via the Administration
   workspace or sidebar. Open PDF Optimization Settings, acknowledge the backup,
   select Balanced, and leave automatic options off for the first trial.
3. Enable, save, then open File list and preview candidates. Select a noncritical
   PDF and choose Optimize Selected PDFs. Examine the original backup and the
   resulting page count, visual clarity, metadata and File content hash/size.
4. Check the PDF Optimization Register and dashboard. Enable upload/existing
   processing only after acceptance. The hourly scheduler honors the configurable
   hour interval and each batch is capped at 25. Failed files require explicit retry.
5. Exclude a file through its Exclude PDF Optimization form action before processing;
   any excluded alias excludes the shared physical file. Do not use for signed,
   encrypted, interactive, protected or external/object-storage documents.

Savings use unique local URL, original recorded size if available, otherwise
current File size; they are logical PDF bytes, not actual filesystem allocation,
backup size or whole-site storage. The report includes small/unprocessed PDFs.
A shared URL is counted once. Original bytes are retained in metadata for
optimized PDFs. Pending means not processed, including below-threshold files.

Recovery: disable the feature and stop workers before inspecting a recovery
journal under site private/pdf_optimizer. Never manually remove its original and
journal until disk hash and File content_hash agree. The next worker reconciles a
known pre- or post-commit state; unknown states fail closed. Restore the verified
site backup if uncertain. Do not run concurrent file renames, deletions,
privacy changes, imports or storage migrations during initial optimization.
A page-count check cannot guarantee semantic equivalence or visual quality;
review sample files at the selected quality. No automatic rewriting of
signed/forms/annotated/embedded-file PDFs is intended.

Acceptance: disposable v16 clean install and base-to-head migrate twice, verify
settings defaults, standard manager vs ordinary users, public/private aliases,
protected documents, signed/encrypted files, insufficient savings, failed GS,
output page count, recovery before/after commit and interrupted jobs; check
File list actions, report drilldown, cards, chart, workspace and dashboard.
Run engine tests with `python -m unittest av_tools.pdf_optimizer.test_engine av_tools.pdf_optimizer.test_service`
from the app directory. A real site test is required before rollout.
