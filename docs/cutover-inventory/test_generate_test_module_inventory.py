import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate_test_module_inventory import (
    ACCEPTED_RENAMES,
    InventoryError,
    RETIRED_DEVELOPMENT_TESTS,
    RETIRED_EXTERNAL_AGENT_TESTS,
    RETAINED_PRODUCT_RENAMES,
    RETAINED_PRODUCT_RENAMES_BATCH2,
    RETAINED_PRODUCT_RENAMES_BATCH3,
    RETAINED_PRODUCT_RENAMES_BATCH4,
    RETAINED_PRODUCT_RENAMES_BATCH5,
    RETAINED_PRODUCT_RENAMES_BATCH6,
    RETAINED_PRODUCT_RENAMES_BATCH7,
    RETAINED_PRODUCT_RENAMES_BATCH8,
    render_inventory,
)


class InventoryRowsTests(unittest.TestCase):
    def setUp(self):
        self.v1 = [*ACCEPTED_RENAMES, "tests/test_absent.py", "tests/test_provider.py",
                   "tests/test_same.py"]
        self.v2 = [*ACCEPTED_RENAMES.values(), "plugins/aquarium/tests/test_same.py"]
        self.provider = ["tests/test_provider.py", "tests/test_same.py"]
        self.candidate_pin = "a" * 40
        self.provider_pin = "b" * 40

    def generate(self):
        return render_inventory(self.v1, self.v2, self.provider,
                                self.candidate_pin, self.provider_pin)

    def test_sorted_rows_match_in_candidate_rename_provider_order(self):
        data = self.generate()
        lines = data.decode("utf-8").splitlines()
        self.assertEqual(lines[0], "v1_path\tmatch_kind\tcandidate_path\tcandidate_revision")
        self.assertTrue(data.endswith(b"\n"))
        self.assertNotIn(b"\r", data)
        rows = [line.split("\t") for line in lines[1:]]
        self.assertEqual([row[0] for row in rows], sorted(self.v1))
        matches = {path: (status, target, revision) for path, status, target, revision in rows}
        self.assertEqual(matches["tests/test_same.py"],
                         ("same-basename", "plugins/aquarium/tests/test_same.py", self.candidate_pin))
        self.assertEqual(matches["tests/test_provider.py"],
                         ("provider-same-basename", "tests/test_provider.py", self.provider_pin))
        self.assertEqual(matches["tests/test_absent.py"], ("no-listed-match", "-", "-"))
        for source, target in ACCEPTED_RENAMES.items():
            self.assertEqual(matches[source], ("accepted-rename", target, self.candidate_pin))

    def test_same_basename_precedes_explicit_rename(self):
        self.v2.append("tests/test_streaming_replay.py")
        self.assertIn(b"tests/test_streaming_replay.py\tsame-basename\ttests/test_streaming_replay.py\t",
                      self.generate())

    def test_retained_product_renames_require_explicit_mode(self):
        self.v1.extend(RETAINED_PRODUCT_RENAMES)
        self.v2.extend(RETAINED_PRODUCT_RENAMES.values())
        historical = self.generate()
        retained = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retain_product_renames=True,
        )
        for source, target in RETAINED_PRODUCT_RENAMES.items():
            self.assertIn(
                f"{source}\tno-listed-match\t-\t-\n".encode(), historical
            )
            self.assertIn(
                f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode(),
                retained,
            )

    def test_second_retained_rename_mode_includes_both_batches(self):
        retained = {**RETAINED_PRODUCT_RENAMES, **RETAINED_PRODUCT_RENAMES_BATCH2}
        self.v1.extend(retained)
        self.v2.extend(retained.values())
        first_batch = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retain_product_renames=True,
        )
        second_batch = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retain_product_renames_batch2=True,
        )
        for source, target in RETAINED_PRODUCT_RENAMES.items():
            expected = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
            self.assertIn(expected, first_batch)
            self.assertIn(expected, second_batch)
        for source, target in RETAINED_PRODUCT_RENAMES_BATCH2.items():
            self.assertIn(f"{source}\tno-listed-match\t-\t-\n".encode(), first_batch)
            self.assertIn(
                f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode(),
                second_batch,
            )

    def test_third_retained_rename_mode_includes_all_batches(self):
        retained = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
        }
        self.v1.extend(retained)
        self.v2.extend(retained.values())
        second_batch = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retain_product_renames_batch2=True,
        )
        third_batch = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retain_product_renames_batch3=True,
        )
        for source, target in {
                **RETAINED_PRODUCT_RENAMES,
                **RETAINED_PRODUCT_RENAMES_BATCH2,
        }.items():
            expected = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
            self.assertIn(expected, second_batch)
            self.assertIn(expected, third_batch)
        for source, target in RETAINED_PRODUCT_RENAMES_BATCH3.items():
            self.assertIn(f"{source}\tno-listed-match\t-\t-\n".encode(), second_batch)
            self.assertIn(
                f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode(),
                third_batch,
            )

    def test_sensory_export_mapping_adds_one_row_to_the_previous_mode(self):
        renames = {**RETAINED_PRODUCT_RENAMES, **RETAINED_PRODUCT_RENAMES_BATCH2,
                   **RETAINED_PRODUCT_RENAMES_BATCH3, **RETAINED_PRODUCT_RENAMES_BATCH4}
        args = (self.v1 + list(renames), self.v2 + list(renames.values()),
                self.provider, self.candidate_pin, self.provider_pin)
        previous = render_inventory(*args, retain_product_renames_batch3=True)
        current = render_inventory(*args, retain_product_renames_batch4=True)
        source, target = next(iter(RETAINED_PRODUCT_RENAMES_BATCH4.items()))
        old_row = f"{source}\tno-listed-match\t-\t-\n".encode()
        new_row = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
        self.assertIn(old_row, previous)
        self.assertEqual(current, previous.replace(old_row, new_row))

    def test_controller_raw_wire_mapping_adds_one_row_to_the_previous_mode(self):
        source = "tests/test_controller_raw_wire.py"
        target = "plugins/aquarium/tests/test_developmental_brain.py"
        previous_renames = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
            **RETAINED_PRODUCT_RENAMES_BATCH4,
        }
        args = (self.v1 + list(previous_renames) + [source],
                self.v2 + list(previous_renames.values()) + [target],
                self.provider, self.candidate_pin, self.provider_pin)
        previous = render_inventory(*args, retain_product_renames_batch4=True)
        current = render_inventory(*args, retain_product_renames_batch5=True)
        old_row = f"{source}\tno-listed-match\t-\t-\n".encode()
        new_row = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
        self.assertEqual(RETAINED_PRODUCT_RENAMES_BATCH5, {source: target})
        self.assertIn(old_row, previous)
        self.assertEqual(current, previous.replace(old_row, new_row))

    def test_pinned_graph_hash_mapping_adds_one_row_to_the_previous_mode(self):
        source = "tests/test_sim_pinned_graph_hash.py"
        target = "plugins/aquarium/tests/test_sim_restore_replay.py"
        previous_renames = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
            **RETAINED_PRODUCT_RENAMES_BATCH4,
            **RETAINED_PRODUCT_RENAMES_BATCH5,
        }
        args = (self.v1 + list(previous_renames) + [source],
                self.v2 + list(previous_renames.values()) + [target],
                self.provider, self.candidate_pin, self.provider_pin)
        previous = render_inventory(*args, retain_product_renames_batch5=True)
        current = render_inventory(*args, retain_product_renames_batch6=True)
        old_row = f"{source}\tno-listed-match\t-\t-\n".encode()
        new_row = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
        self.assertEqual(RETAINED_PRODUCT_RENAMES_BATCH6, {source: target})
        self.assertIn(old_row, previous)
        self.assertEqual(current, previous.replace(old_row, new_row))

    def test_legion_http_cleanup_mapping_adds_one_row_to_the_previous_mode(self):
        source = "tests/test_legion_http_response_cleanup.py"
        target = "tests/test_gpu_legion_canary.py"
        previous_renames = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
            **RETAINED_PRODUCT_RENAMES_BATCH4,
            **RETAINED_PRODUCT_RENAMES_BATCH5,
            **RETAINED_PRODUCT_RENAMES_BATCH6,
        }
        args = (self.v1 + list(previous_renames) + [source],
                self.v2 + list(previous_renames.values()) + [target],
                self.provider, self.candidate_pin, self.provider_pin)
        previous = render_inventory(*args, retain_product_renames_batch6=True)
        current = render_inventory(*args, retain_product_renames_batch7=True)
        old_row = f"{source}\tno-listed-match\t-\t-\n".encode()
        new_row = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
        self.assertEqual(RETAINED_PRODUCT_RENAMES_BATCH7, {source: target})
        self.assertIn(old_row, previous)
        self.assertEqual(current, previous.replace(old_row, new_row))

    def test_room_designer_source_build_adds_final_mapping(self):
        source = "tests/test_package_room_designer.py"
        target = "tests/test_room_designer_source_build.py"
        previous_renames = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
            **RETAINED_PRODUCT_RENAMES_BATCH4,
            **RETAINED_PRODUCT_RENAMES_BATCH5,
            **RETAINED_PRODUCT_RENAMES_BATCH6,
            **RETAINED_PRODUCT_RENAMES_BATCH7,
        }
        args = (self.v1 + list(previous_renames) + [source],
                self.v2 + list(previous_renames.values()) + [target],
                self.provider, self.candidate_pin, self.provider_pin)
        previous = render_inventory(*args, retain_product_renames_batch7=True)
        current = render_inventory(*args, retain_product_renames_batch8=True)
        old_row = f"{source}\tno-listed-match\t-\t-\n".encode()
        new_row = f"{source}\taccepted-rename\t{target}\t{self.candidate_pin}\n".encode()
        self.assertEqual(RETAINED_PRODUCT_RENAMES_BATCH8, {source: target})
        self.assertIn(old_row, previous)
        self.assertEqual(current, previous.replace(old_row, new_row))

    def test_missing_rename_target_fails_even_when_provider_matches(self):
        self.v2.remove(ACCEPTED_RENAMES["tests/test_streaming_replay.py"])
        self.provider.append("tests/test_streaming_replay.py")
        with self.assertRaisesRegex(InventoryError, "Accepted rename target is missing"):
            self.generate()

    def test_missing_frozen_source_fails(self):
        self.v1.remove("tests/test_streaming_replay.py")
        with self.assertRaisesRegex(InventoryError, "Frozen rename source is missing"):
            self.generate()

    def test_duplicates_fail_for_each_tree(self):
        for paths, label in ((self.v1, "V1"), (self.v2, "V2"), (self.provider, "provider")):
            with self.subTest(tree=label):
                paths.append("tests/nested/" + Path(paths[0]).name)
                with self.assertRaisesRegex(InventoryError, f"Duplicate {label} test basename"):
                    self.generate()
                paths.pop()

    def test_explicit_scope_reclassifies_exact_frozen_paths_only(self):
        self.v1.extend(RETIRED_DEVELOPMENT_TESTS)
        additional = ["tests/test_spartan_new.py", "tests/test_agent_heartbeat.py",
                      "tests/test_gpu_legion_placement.py"]
        self.v1.extend(additional)
        active = "tests/test_spartan_inflight_audit.py"
        provider_only = "tests/test_spartan_patch_preflight.py"
        self.v2.append(active)
        self.provider.append(provider_only)
        historical = self.generate()
        scoped_lines = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retire_development_automation=True,
        ).decode("utf-8").splitlines()
        self.assertEqual(scoped_lines[0],
                         "v1_path\tmatch_kind\tcandidate_path\tcandidate_revision\tscope_rationale")
        rows = {row[0]: row[1:] for row in (line.split("\t") for line in scoped_lines[1:])}
        self.assertEqual(len(RETIRED_DEVELOPMENT_TESTS), 28)
        self.assertEqual({path for path, row in rows.items() if row[0] == "intentionally-retired"},
                         set(RETIRED_DEVELOPMENT_TESTS))
        self.assertEqual(rows[active], ["intentionally-retired", active, self.candidate_pin,
                                        RETIRED_DEVELOPMENT_TESTS[active]])
        self.assertEqual(rows[provider_only], ["intentionally-retired", provider_only, self.provider_pin,
                                               RETIRED_DEVELOPMENT_TESTS[provider_only]])
        absent = "tests/test_spartan_worktree.py"
        self.assertEqual(rows[absent], ["intentionally-retired", "-", "-",
                                        RETIRED_DEVELOPMENT_TESTS[absent]])
        for path in additional:
            self.assertEqual(rows[path], ["no-listed-match", "-", "-", "-"])
        self.assertEqual(rows["tests/test_same.py"], ["same-basename",
                         "plugins/aquarium/tests/test_same.py", self.candidate_pin, "-"])
        self.assertEqual(historical, self.generate())
        self.assertIn(f"{active}\tsame-basename\t{active}\t".encode(), historical)
        self.assertIn(f"{absent}\tno-listed-match\t-\t-\n".encode(), historical)
        self.assertNotIn(b"intentionally-retired", historical)

    def test_scope_uses_full_frozen_path_instead_of_basename(self):
        self.v1.append("tests/nested/test_spartan_worktree.py")
        scoped = render_inventory(self.v1, self.v2, self.provider,
                                  self.candidate_pin, self.provider_pin,
                                  retire_development_automation=True)
        self.assertIn(b"tests/nested/test_spartan_worktree.py\tno-listed-match\t-\t-\t-\n",
                      scoped)

    def test_final_scope_adds_only_three_external_agent_paths(self):
        self.v1.extend(RETIRED_DEVELOPMENT_TESTS)
        self.v1.extend(RETIRED_EXTERNAL_AGENT_TESTS)
        active = "tests/test_agent_heartbeat.py"
        provider_only = "tests/test_agent_key_lifecycle.py"
        absent = "tests/test_external_agent_ingress_limit.py"
        self.v2.append("plugins/aquarium/" + active)
        self.provider.append(provider_only)
        self.v1.append("tests/test_noosphere_key_lifecycle.py")
        self.v2.append("tests/test_noosphere_key_lifecycle.py")

        initial = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retire_development_automation=True,
        )
        final = render_inventory(
            self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
            retire_development_automation_final=True,
        )
        initial_lines = initial.decode("utf-8").splitlines()
        final_lines = final.decode("utf-8").splitlines()
        self.assertEqual(initial_lines[0], final_lines[0])
        initial_rows = {row[0]: row[1:] for row in (line.split("\t") for line in initial_lines[1:])}
        final_rows = {row[0]: row[1:] for row in (line.split("\t") for line in final_lines[1:])}
        self.assertEqual({path for path in initial_rows if initial_rows[path] != final_rows[path]},
                         set(RETIRED_EXTERNAL_AGENT_TESTS))
        self.assertEqual(len([row for row in final_rows.values() if row[0] == "intentionally-retired"]),
                         31)
        self.assertEqual(initial_rows[active], ["same-basename", "plugins/aquarium/" + active,
                                                self.candidate_pin, "-"])
        self.assertEqual(initial_rows[provider_only], ["provider-same-basename", provider_only,
                                                       self.provider_pin, "-"])
        self.assertEqual(initial_rows[absent], ["no-listed-match", "-", "-", "-"])
        for path in RETIRED_EXTERNAL_AGENT_TESTS:
            self.assertEqual(final_rows[path], ["intentionally-retired", *initial_rows[path][1:3],
                                                RETIRED_EXTERNAL_AGENT_TESTS[path]])
            self.assertIn("#1811", final_rows[path][3])

    def test_final_scope_uses_exact_frozen_path(self):
        nested_path = "tests/nested/test_agent_heartbeat.py"
        self.v1.append(nested_path)
        final = render_inventory(self.v1, self.v2, self.provider,
                                 self.candidate_pin, self.provider_pin,
                                 retire_development_automation_final=True)
        self.assertIn(f"{nested_path}\tno-listed-match\t-\t-\t-\n".encode(), final)

    def test_cpu_worker_scope_adds_only_one_row_to_final_scope(self):
        worker = "tests/test_cpu_legion.py"
        capacity = "tests/test_cpu_legion_capacity.py"
        room_builder = "tests/test_package_room_designer.py"
        self.v1.extend(RETIRED_DEVELOPMENT_TESTS)
        self.v1.extend(RETIRED_EXTERNAL_AGENT_TESTS)
        self.v1.extend([worker, capacity, room_builder])
        self.v2.append(capacity)

        def rows(**scope):
            data = render_inventory(
                self.v1, self.v2, self.provider, self.candidate_pin, self.provider_pin,
                retire_development_automation_final=True, **scope,
            )
            return {row[0]: row[1:] for row in
                    (line.split("\t") for line in data.decode("utf-8").splitlines()[1:])}

        final = rows()
        updated = rows(retire_legacy_cpu_worker_test=True)
        self.assertEqual({path for path in final if final[path] != updated[path]}, {worker})
        self.assertEqual(final[worker], ["no-listed-match", "-", "-", "-"])
        self.assertEqual(updated[worker], ["intentionally-retired", "-", "-",
                                          "Legacy CPU software-development worker retired by #1804 and #1830"])
        self.assertEqual(updated[capacity], ["same-basename", capacity, self.candidate_pin, "-"])
        self.assertEqual(updated[room_builder], ["no-listed-match", "-", "-", "-"])
        self.assertEqual(sum(row[0] == "intentionally-retired" for row in final.values()), 31)
        self.assertEqual(sum(row[0] == "intentionally-retired" for row in updated.values()), 32)
        self.assertEqual(sum(row[0] == "no-listed-match" for row in updated.values()),
                         sum(row[0] == "no-listed-match" for row in final.values()) - 1)
        self.assertEqual(len(updated), len(final))

    def test_cpu_worker_scope_uses_exact_frozen_path(self):
        nested_path = "tests/nested/test_cpu_legion.py"
        self.v1.append(nested_path)
        scoped = render_inventory(self.v1, self.v2, self.provider,
                                  self.candidate_pin, self.provider_pin,
                                  retire_legacy_cpu_worker_test=True)
        self.assertIn(f"{nested_path}\tno-listed-match\t-\t-\t-\n".encode(), scoped)
        self.assertNotIn(b"intentionally-retired", scoped)


class InventoryCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "candidate repo"
        self.provider_repo = self.root / "provider repo"
        retained = {
            **RETAINED_PRODUCT_RENAMES,
            **RETAINED_PRODUCT_RENAMES_BATCH2,
            **RETAINED_PRODUCT_RENAMES_BATCH3,
            **RETAINED_PRODUCT_RENAMES_BATCH4,
            **RETAINED_PRODUCT_RENAMES_BATCH5,
            **RETAINED_PRODUCT_RENAMES_BATCH6,
            **RETAINED_PRODUCT_RENAMES_BATCH7,
            **RETAINED_PRODUCT_RENAMES_BATCH8,
        }
        for repo in (self.repo, self.provider_repo):
            repo.mkdir()
            self.git(repo, "init", "-q")
        for path in [*ACCEPTED_RENAMES, "tests/nested/test_same.py", "tests/test_provider.py",
                     "tests/test_absent.py", "tests/test_spartan_worktree.py",
                     "tests/test_agent_heartbeat.py", "tests/test_cpu_legion.py",
                     *retained]:
            self.write(self.repo, path)
        self.v1 = self.commit(self.repo)
        shutil.rmtree(self.repo / "tests")
        for path in [*ACCEPTED_RENAMES.values(), "integration_tests/test_same.py",
                     *retained.values(), "tests/helper.py",
                     "examples/test_absent.py", "tests/test_ignore.txt"]:
            self.write(self.repo, path)
        self.v2 = self.commit(self.repo)
        self.write(self.provider_repo, "tests/test_provider.py")
        self.provider = self.commit(self.provider_repo)

    def git(self, repo, *args):
        return subprocess.check_output(
            ["git", "-C", str(repo), "-c", "user.name=Inventory Test",
             "-c", "user.email=inventory@example.invalid", "-c", "commit.gpgsign=false", *args]
        ).strip().decode("ascii")

    def write(self, repo, path):
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# fixture\n", encoding="utf-8")

    def commit(self, repo):
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "-qm", "snapshot")
        return self.git(repo, "rev-parse", "HEAD")

    def cli(self, *args, candidate=None):
        script = Path(__file__).with_name("generate_test_module_inventory.py")
        return subprocess.run(
            [sys.executable, str(script), "--repo", str(self.repo),
             "--provider-repo", str(self.provider_repo), "--v1", self.v1,
             "--candidate", candidate if candidate is not None else self.v2,
             "--provider", self.provider, *args],
            capture_output=True, check=False, cwd=self.root,
        )

    def test_pinned_commits_ignore_current_files_and_replacement_refs(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"tests/nested/test_same.py\tsame-basename\tintegration_tests/test_same.py\t",
                      result.stdout)
        self.assertIn(b"tests/test_absent.py\tno-listed-match\t-\t-\n", result.stdout)
        self.assertNotIn(b"test_ignore", result.stdout)
        self.write(self.repo, "tests/test_absent.py")
        changed = self.commit(self.repo)
        self.git(self.repo, "replace", self.v2, changed)
        self.assertEqual(self.cli().stdout, result.stdout)

    def test_check_compares_exact_bytes_and_does_not_rewrite(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.root / "inventory.tsv"
        saved.write_bytes(result.stdout)
        self.assertEqual(self.cli("--check", str(saved)).returncode, 0)
        malformed = result.stdout.replace(b"\n", b"\r\n")
        saved.write_bytes(malformed)
        failed = self.cli("--check", str(saved))
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(failed.stdout, b"")
        self.assertEqual(saved.read_bytes(), malformed)

    def test_scope_flag_generates_and_checks_separate_inventory(self):
        historical = self.cli()
        scoped = self.cli("--retire-development-automation")
        self.assertEqual(scoped.returncode, 0, scoped.stderr)
        self.assertIn(b"tests/test_spartan_worktree.py\tintentionally-retired\t-\t-\t", scoped.stdout)
        self.assertIn(b"tests/test_spartan_worktree.py\tno-listed-match\t-\t-\n", historical.stdout)
        saved = self.root / "scoped.tsv"
        saved.write_bytes(scoped.stdout)
        self.assertEqual(self.cli("--retire-development-automation", "--check", str(saved)).returncode,
                         0)
        self.assertEqual(self.cli("--check", str(saved)).returncode, 1)

    def test_final_scope_flag_is_independent_and_reproducible(self):
        historical = self.cli()
        initial = self.cli("--retire-development-automation")
        final = self.cli("--retire-development-automation-final")
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertIn(b"tests/test_agent_heartbeat.py\tno-listed-match\t-\t-\n", historical.stdout)
        self.assertIn(b"tests/test_agent_heartbeat.py\tno-listed-match\t-\t-\t-\n", initial.stdout)
        self.assertIn(b"tests/test_agent_heartbeat.py\tintentionally-retired\t-\t-\t", final.stdout)
        saved = self.root / "final-scoped.tsv"
        saved.write_bytes(final.stdout)
        self.assertEqual(self.cli("--retire-development-automation-final", "--check", str(saved)).returncode,
                         0)
        self.assertEqual(self.cli("--retire-development-automation", "--check", str(saved)).returncode,
                         1)
        self.assertEqual(self.cli("--retire-development-automation",
                                  "--retire-development-automation-final").returncode, 2)

    def test_cpu_worker_scope_flag_is_independent_and_reproducible(self):
        flag = "--retire-legacy-cpu-worker-test"
        final_flag = "--retire-development-automation-final"
        historical = self.cli()
        final = self.cli(final_flag)
        scoped = self.cli(flag)
        combined = self.cli(final_flag, flag)
        self.assertEqual(scoped.returncode, 0, scoped.stderr)
        self.assertEqual(combined.returncode, 0, combined.stderr)
        self.assertIn(b"tests/test_cpu_legion.py\tno-listed-match\t-\t-\n", historical.stdout)
        self.assertIn(b"tests/test_cpu_legion.py\tno-listed-match\t-\t-\t-\n", final.stdout)
        self.assertIn(b"tests/test_cpu_legion.py\tintentionally-retired\t-\t-\t", scoped.stdout)
        self.assertIn(b"tests/test_spartan_worktree.py\tno-listed-match\t-\t-\t-\n", scoped.stdout)
        self.assertIn(b"tests/test_agent_heartbeat.py\tintentionally-retired\t-\t-\t", combined.stdout)
        self.assertIn(b"tests/test_cpu_legion.py\tintentionally-retired\t-\t-\t", combined.stdout)
        saved = self.root / "cpu-scoped.tsv"
        saved.write_bytes(combined.stdout)
        self.assertEqual(self.cli(final_flag, flag, "--check", str(saved)).returncode, 0)
        self.assertEqual(self.cli(final_flag, "--check", str(saved)).returncode, 1)

    def test_room_designer_batch8_is_cumulative_and_reproducible(self):
        previous = self.cli("--retain-product-renames-batch7")
        final = self.cli("--retain-product-renames-batch8")
        source = b"tests/test_package_room_designer.py"
        target = b"tests/test_room_designer_source_build.py"
        self.assertEqual(previous.returncode, 0, previous.stderr)
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertIn(source + b"\tno-listed-match\t-\t-\n", previous.stdout)
        self.assertIn(source + b"\taccepted-rename\t" + target + b"\t", final.stdout)
        saved = self.root / "room-designer-final.tsv"
        saved.write_bytes(final.stdout)
        self.assertEqual(self.cli("--retain-product-renames-batch8",
                                  "--check", str(saved)).returncode, 0)
        self.assertEqual(self.cli("--retain-product-renames-batch7",
                                  "--check", str(saved)).returncode, 1)

    def test_rejects_non_commit_and_unpinned_revisions(self):
        blob = self.git(self.repo, "rev-parse", f"{self.v2}:tests/helper.py")
        for pin in ("HEAD", self.v2[:7], "0" * 40, blob):
            with self.subTest(pin=pin):
                result = self.cli(candidate=pin)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
