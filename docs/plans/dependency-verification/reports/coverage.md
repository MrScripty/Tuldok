# Research dependency inventory

The [project contract](../../../contracts/project-folder.md) defines the declaration
boundary. A **current** managed result needs a successful run, matching inputs
and intact outputs. Local evidence can establish reuse on this machine. Independent
reproduction requires a fresh execution and comparison. Old runs remain history.

## Project folders

`dependencies.capture` binds each operation to its effective definition references,
routing and delivered files. A file record covers its logical name, resolved target,
mode and SHA-256. Directories cover membership and descendants. Version 1 records
are stored locally with runs. `builds.status` combines that evidence with definitions,
input run IDs, import and annotation evidence, and output integrity. Planning uses
the same status for the requested dependency closure. A missing or incompatible
record requires approval to rebuild. Declining leaves earlier runs and files intact.

The table names test modules under `tests/test_tuldok_project_*.py` by suffix.
Each row includes a changed input and its control or recovery.

| Execution path | Inputs and verification point | Evidence or refusal and tests |
| --- | --- | --- |
| Git delivery and cache repair | Commit, root, code selection, tracked archive rules, links, bytes and mode. Isolated Git object view at extraction, local tree receipt at reuse and validation before accepting a run | Private attributes and local refs have no effect. A failed receipt causes re-extraction. **snapshot**, **integrity**, **steps** shared and copied damage, **dependencies** direct, linked, redirected and substituted scripts |
| File and line import | Relative source in delivered commit or owner-approved external source, patterns, selected filenames, links and bytes. Import evidence checked on reuse and consumption | Excluded files leave products intact. Changes or unreadable inputs block reuse. **steps**, **build_requests** |
| Freeze and annotations | Selected import run, task definitions, annotation values and states, selection and split settings. Check staged annotations and upstream integrity | Changed labels rebuild the dependent branch. **steps**, **annotations**, **annotation_rows**, **dependencies** study |
| Built-in generation | Prompts, model, seeds, settings, inputs and configured endpoint. Capture routing and validate responses | Endpoint and prompt edits invalidate generation. Renames preserve it. **pumas**, **generations** |
| Embedding and selection | Source run, model, effective local defaults, prefix, endpoint or selected record IDs. Recheck failed run and partial output before resuming | Stale vectors cannot back current curation. Selection edits retain the source. **curation**, **service** |
| Automated annotation and review | Data and tasks, command or endpoint, settings, staged records and partial output digest | Retry skips work only with intact proof. Changed script or damaged partial output restarts. **annotate_step**, **annotation_kinds**, **service** |
| Custom generators, transforms and steps | Literal executable or local Python module, declared files and directories, settings, environment, inputs and outputs. Resolve delivered and dirty paths, verify again at launch and completion | Script or linked helper edits rebuild only consumers. **dependencies** custom step and independent study, **builds** |
| Architectures and training | Model entry, implementation sources, inline or file configuration, recipe, parameters, data run IDs and weights | Check definition fingerprints and product hashes. Edits leave unrelated subjects reusable. **dependencies**, **builds**, **model_graph**, **training** |
| Environment requirements | Declared Python, device, packages, installation specification and linked requirements file. Compare run probe with declaration and check connected interpreter before use | A changed requirement affects its consumers. **environments**, **builds**, **dependencies** linked requirements |
| Cost estimates | Estimator command and declared sources, settings, definition text and input run IDs | Recheck before cleanup. Hide stale measurements. Estimator-only changes preserve training. **builds_commands**, **dependencies** |
| Grids and successive halving | Recipe and input closure, trial settings, run IDs and completed trial status. Validate before using previous trials | Reuse intact trials, repair missing trials and refuse stale plans. **sweeps**, **dependencies** |
| Experiments and benchmark subjects | Cases, subject recipe and product, command, settings and per-subject definition. Verify run links and digest of imported observations and summaries | Rebuild damaged or changed subjects independently. **builds**, **result_rows**, **dependencies**, **assessment** |
| Comparisons, assessments and publication | Current subject chain, observation evidence, reference files, objectives, provenance and tolerances | Missing evidence or altered rows cannot certify current research. Manual and historical observations stay distinguishable. **assessment**, **benchmark_evidence**, **comparing**, **results**, **case_inspection** |
| Serving and inference | Training run and product, serving module, environment and approved session. Recheck on launch, after waiting for a prediction slot and before returning a prediction | A changed module expires the session without retraining. **serving**, **http**, browser serving |
| CLI and direct Python | Requested closure, confirmation and prepared inputs. Validate before dispatch and accepting output | Changes during confirmation or execution stop the build. **cli**, **dependencies** real CLI, **builds_commands** |
| Workspace, agents and queued workers | Plan review digest, permissions, commit, code selection, definitions, routing and upstream runs. Bind external inputs on owner approval. Recheck queue and step | Expired or changed requests require fresh review. **build_requests**, **service**, **http**, **browser_project_workspace_actions.cjs** |
| Scratch, adopted products and recovery | Working files for scratch, explicit external provenance for adoption, interrupted runs and partial outputs on recovery | Preserve special provenance. Scratch cannot certify a committed reproduction. **adoption**, **builds**, **build_requests**, **acceptance_case_inspection.py** |
| Snapshot and history bundles | Selected Git archive, link containment, nonempty required directories, script within a directory, import selections and required files. Check both review and creation before writing | Reject incomplete delivery with path and remedy. Preserve exclusions and unavailable history warnings. **desktop** direct and linked repair, **check**, **acceptance_text_project.py** independent recipient |

## Catalog-backed workspace

These operations have their own immutable release, run and package formats.
They do not look up project-folder products. GUI, CLI and agent callers use
the same domain operations for each format. Tests below use the `tests/test_*.py`
prefix. A catalog run is evidence of its recorded inputs. It does not authorize
a claim about an edited working tree.

| Execution path | Inputs and recheck | Tests for valid and changed or incomplete evidence |
| --- | --- | --- |
| Dataset releases and frozen recipe inputs | `dataset_releases` checks revisions, chosen assets, annotations, split seed, hashes and archived content on preview, publication and capture | **release_preview**, **frozen_recipe_inputs**, **run_recipe_inputs** |
| Built-in training, validation and exports | `pipeline` validates graph, adapters and definition identity. `runs` checks staged material, release and runtime when executing or retrying | **pipeline**, **runs**, **image_training**, **text_training**, **audio_training**, **mesh_runs**, **sequence_runs**, **spatial_runs**, **export_runs** |
| External recipes and experiment admission | `recipe_contract` checks bound material. `recipe_process` and `runtime_snapshots` isolate source and runtime. `experiments` checks study epoch and admission | **external_runs**, **experiments**, **recipe_process**, **runtime_snapshots**, **agent_workflow**, **agent_project_snapshots** |
| Model comparison, publication, package inference and independent verification | `runs` verifies artifacts and model evidence. `run_publication` reconciles interrupted writes. `candidate_packages` checks package digest, transforms, checkpoint and runtime before inference | **model_evidence**, **one_fit_evidence**, **run_publication_recovery**, **candidate_packages**, **extension_inference_contract** |

## Boundaries

Declare helpers, dynamically selected scripts, model implementations and data
that matter to a result. No project code runs during export review. Absolute
private sources, local credentials, installed environments, products and database
receipts stay local. A service changing behind the same endpoint or an undeclared
runtime option is outside file verification. Use declared parameters and a compatible
runtime. Nondeterministic work needs scientific tolerances and recorded provenance.
The integrity cache assumes ordinary filesystem metadata and a trusted local store.

## Follow-up regressions

* In **service**, test_reassigning_a_subject_does_not_relabel_its_previous_observations
  exercises the results API, chart and SVG, generated HTML, recipe detail, map
  and save before and after a recipe replacement. The historical table remains
  readable. Only the unchanged control scores until the replacement runs.
* **annotate_step** and **curation** change prior labels and embedding vectors
  at launch. The worker reads a separately verified copy. **annotate_step**
  also alters staging before acceptance and checks a full retry.
* **dependencies** test_cli_binds_every_external_import_before_the_first_job
  checks a declined plan without private reads, then prompted and automatic
  approval, changed selected bytes, fresh approval and zero repeat jobs.
* **desktop** test_versioned_python_entry_point,
  test_absolute_python_entry_point_via_link and
  test_python_module_flags_require_the_delivered_local_module exercise
  nonempty directory omissions in both export modes and both entry points.
  The same command parser supplies build and estimate evidence.
* **snapshot** tests relative and human dates, inherited overrides, a
  legacy receipt and refusal without clock control. **dependencies**
  test_generator_seed_from_relative_archive_date verifies six numbers
  against an independent seed, incremental and clean builds and no-op runs.
* **service** test_saved_results_retain_their_recipe_in_an_empty_recipient_store
  verifies a saved CSV in a new schema after a subject changes. **results**
  checks both CSV formats and rejects inconsistent attribution. **charts**
  labels unbound historical scores. **assessment**
  test_matching_numbers_for_a_different_producer_cannot_verify_reproduction
  keeps matching statistics with a different cited recipe from certifying a match.

* **result_rows** MeasuredSubjects removes a measured subject, reopens
  both kinds of bundle in new stores and verifies no repeat work. Removing
  a subject while another score is stale checks refusal before either
  file changes.
* **service** test_legacy_scores_survive_without_becoming_a_new_recipes_measurements
  checks the original 13 columns, two empty stores, HTML, SVG, recipe
  details, map, comparison, axes and intervals. **result_rows**
  test_imported_values_require_their_own_producer_for_attribution checks
  explicit and missing identities. **assessment**
  test_unbound_legacy_publication_requires_its_original_benchmark checks
  matching and unavailable evidence for the historical format.
* **desktop** test_module_search_path_packages_and_wrapped_scripts
  checks module files, initializers, package entry points, env wrappers,
  both export modes, direct capture and clean recipient builds.
  test_unresolved_local_package_and_ambiguous_env_wrappers_are_refused
  covers incomplete packages and wrappers that change command resolution.
* **snapshot** test_archive_shorthand_uses_full_object_ids_and_replaces_short_receipts
  covers shorthand commit, parent and tree IDs, a valid older receipt
  and independent cold extraction.
* **snapshot** test_historical_reads_always_use_the_actual_commit_tree_and_blob
  checks replacement refs against both historical bytes and changed paths.
* **result_rows** test_edited_benchmark_revalidates_an_unchanged_summary_before_any_write
  checks a newly required statistic, an unrelated pending edit and a valid rename.
* **dependencies** test_zip_subdirectory_edit_rebuilds_without_explicit_sources
  checks an implicit archive dependency and cold versus incremental output.
  **desktop** test_archive_search_prefix_is_one_dependency_in_capture_and_each_export
  and test_ignored_initializer_does_not_enter_committed_module_lookup check
  both bundle modes and an ignored local file at a fixed commit.
* **result_rows** test_measured_arguments_and_common_settings_survive_both_exports
  checks shared and per-subject settings, pure title changes and both Git modes.
  test_legacy_producer_labels_do_not_establish_the_measured_arguments
  covers controls and recipes from older files, including charts and joins.
  **assessment** test_equal_statistics_cannot_substitute_for_control_identity
  checks that matching numbers alone cannot verify a different control.
* **result_rows** test_recipient_rechecks_the_dependencies_of_each_subject
  varies estimate, training, settings, scoring, dataset generator, dataset
  definition, recipe and environment under stable references.
  **assessment** test_identical_numbers_after_a_training_edit_need_a_new_publication
  distinguishes equal scores from input agreement, including missing receipts.
* **assessment** test_upgrade_reconstructs_the_original_chain_without_rebuilding
  removes the schema column, opens the older store and publishes the original runs.
  test_incomplete_or_inconsistent_receipt_offers_selective_recovery checks a
  lost capture, partial and altered digests and a changed recipe link. Only
  the affected subject reruns and publication is blocked until recovery.
* **assessment** test_cited_chain_distinguishes_equal_fits_and_keeps_numeric_comparisons
  changes training settings to give an identical fit. A rename or estimator
  edit preserves the verdict. test_cited_chain_uses_delivered_bytes_and_rejects_missing_sources
  checks a source-only edit and an incomplete cited project.
* **desktop** test_python_search_cannot_supply_a_missing_main_from_another_package
  verifies both exports and run capture with unrelated and shadowed
  archives and a later directory. test_archive_entry_requires_a_runnable_package_in_search_order
  swaps root order for a package and submodule. test_zip_namespace_requires_an_importable_directory
  checks ZIP-only namespaces with real recipient builds.
* **dependencies** test_safe_path_module_edit_invalidates_the_published_experiment
  compares a managed publication and an independent clone after changing
  the selected generator and a shadowed copy. test_local_search_override_cannot_change_a_managed_module
  checks local launch options and reuse of an earlier run. **desktop**
  tests interpreter flags, env wrappers, empty path components and rejection
  of both exports. **annotate_step** runs a module with a shadowing script.
* **dependencies** test_missing_output_on_a_recipe_link_rebuilds_the_recipe_once
  and test_malformed_input_link_can_be_recovered_on_a_current_project
  check both plans, refusal to publish, decline, repair and reuse.
  test_missing_annotation_hash_is_repairable_during_upgrade and
  test_wrong_annotation_filename_cannot_hide_behind_a_known_blob check
  the recorded task, file, blob and digest before restoring linked scores.
* **assessment** test_cited_steps_require_complete_execution_settings
  checks malformed historical steps, a valid current checkout and restored
  evidence. test_identical_numbers_after_a_training_edit_need_a_new_publication
  checks a missing input digest. Both retain numerical comparisons while
  withholding verification. Tests for missing and conflicting producers
  require withholding the comparison itself.
* **dependencies** test_bad_annotation_digest_requires_rebuilding_the_freeze,
  test_upgrade_cannot_restore_a_wrong_annotation_digest,
  test_false_absence_cannot_replace_a_frozen_label and
  test_unavailable_producing_commit_cannot_restore_a_frozen_label
  check the original commit before reuse, publication and upgrade.
  test_new_blob_cannot_hide_a_label_edit and
  test_new_blob_and_digest_cannot_replace_the_producing_revision compare
  the repaired study to a fresh clone. **snapshot**
  test_file_identity_uses_git_bytes_once_across_revisions,
  test_missing_blob_is_unknown_even_after_a_verified_read and
  test_mismatched_blob_bytes_never_enter_the_digest_cache check cache
  reuse, bounds and unavailable or inconsistent Git data.
