"""冻结规格的 Changed by 回链只能迁移到同节的新 Changes。"""
from pathlib import Path

from helpers import FIXTURES, RepoCase, approved, plan_text, spec_text


FROZEN = "docs/architecture/01-frozen/spec.md"
PREVIOUS = "docs/architecture/02-previous/spec.md"
REPLACEMENT = "docs/architecture/03-replacement/spec.md"
OTHER = "docs/architecture/04-other/spec.md"
OLD_LINK = "Changed by: 02（§接口）"
NEW_LINK = "Changed by: 03（§接口）"
CHANGE = "Changes: 01 §接口（增补）"


class FrozenRetarget(RepoCase):
    TIER = "lite"

    def setUp(self):
        super().setUp()
        self.frozen = (Path(FIXTURES) / "frozen-retarget.md").read_text(encoding="utf-8")
        self.repo.write(FROZEN, self.frozen)
        self.repo.write(PREVIOUS, self.spec("02", CHANGE))
        self.repo.commit("original backlink")

    def spec(self, number, headers="", status="draft"):
        return spec_text(title=number + " · 后续规格", status=status, tier="lite — 测试用", header_extra=headers)

    def retarget(self, new_link=NEW_LINK, previous=None, new_change=CHANGE, frozen=None):
        body = self.frozen if frozen is None else frozen
        self.repo.write(FROZEN, body.replace(OLD_LINK + "\n", new_link + "\n" if new_link else ""))
        self.repo.write(PREVIOUS, self.spec("02") if previous is None else previous)
        self.repo.write(REPLACEMENT, self.spec("03", new_change))
        self.repo.stage("-A")
        return self.repo.run("--staged")

    def assertFrozen(self, result):
        self.assertEqual(1, result.code, result.dump())
        self.assertFinding(result, "拦", "frozen", FROZEN + ":")

    def test_draft_target_can_retarget_to_a_new_spec_on_the_same_section(self):
        self.assertClean(self.retarget())

    def test_ready_target_can_retarget_to_a_new_spec_on_the_same_section(self):
        self.repo.write("docs/architecture/02-previous/plan.md", plan_text())
        previous = self.spec("02", approved(quote="02 改 ready"), status="ready")
        self.assertClean(self.retarget(previous=previous))

    def test_implemented_target_cannot_retarget(self):
        previous = self.spec("02", approved(state="implemented", quote="02 验收通过"), status="implemented")
        result = self.retarget(previous=previous)
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_removing_the_old_target_and_reusing_its_number_cannot_retarget(self):
        reused = "docs/architecture/02-unrelated/spec.md"
        self.repo.write(REPLACEMENT, self.spec("03"))
        self.repo.commit("replacement spec already exists")
        self.repo.remove(PREVIOUS)
        self.repo.write(reused, "# 02 · 无关规格\n\nStatus: draft\nTier: lite — 测试用\n\n## 目标\n另一个目标。\n")
        self.repo.write(FROZEN, self.frozen.replace(OLD_LINK, NEW_LINK))
        self.repo.write(REPLACEMENT, self.spec("03", CHANGE))
        self.repo.stage("-A")
        self.assertIn("D\t" + PREVIOUS, self.repo.git("diff", "--cached", "--name-status", "-M"))
        result = self.repo.run("--staged")
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_previous_target_must_remove_corresponding_changes(self):
        self.assertFrozen(self.retarget(previous=self.spec("02", CHANGE)))

    def test_cannot_remove_without_adding_a_replacement(self):
        result = self.retarget(new_link="", new_change="")
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_cannot_retarget_to_another_section_with_a_similar_name(self):
        result = self.retarget(new_link="Changed by: 03（§接口安全）", new_change="Changes: 01 §接口安全（增补）")
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_cannot_change_another_header_line_while_retargeting(self):
        result = self.retarget(frozen=self.frozen.replace("Tier: lite", "Tier: standard"))
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_replacement_requires_reciprocal_changes(self):
        result = self.retarget(new_change="")
        self.assertFrozen(result)
        self.assertFinding(result, "拦", "pairs", FROZEN + ":")

    def test_existing_backlink_cannot_be_reused_by_regrouping_it(self):
        self.frozen = self.frozen.replace(OLD_LINK, OLD_LINK + "；03（§接口）")
        self.repo.write(FROZEN, self.frozen)
        self.repo.write(REPLACEMENT, self.spec("03", CHANGE))
        self.repo.commit("two backlinks on the same line")
        self.repo.write(FROZEN, self.frozen.replace(OLD_LINK + "；03（§接口）", NEW_LINK))
        self.repo.write(PREVIOUS, self.spec("02"))
        self.repo.stage("-A")
        result = self.repo.run("--staged")
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_copy_of_an_existing_backlink_is_not_a_new_target(self):
        self.frozen = self.frozen.replace(OLD_LINK, OLD_LINK + "\n" + NEW_LINK)
        self.repo.write(FROZEN, self.frozen)
        self.repo.write(REPLACEMENT, self.spec("03", CHANGE))
        self.repo.commit("replacement was already linked")
        result = self.retarget()
        self.assertFrozen(result)
        self.assertNoFinding(result, "pairs")

    def test_grouped_backlink_can_retarget_while_preserving_another_entry(self):
        self.frozen = self.frozen.replace(OLD_LINK, OLD_LINK + "；03（§接口）")
        self.repo.write(FROZEN, self.frozen)
        self.repo.write(REPLACEMENT, self.spec("03", CHANGE))
        self.repo.commit("two backlinks on the same line")
        self.repo.write(FROZEN, self.frozen.replace(OLD_LINK + "；03（§接口）", NEW_LINK + "；04（§接口）"))
        self.repo.write(PREVIOUS, self.spec("02"))
        self.repo.write(OTHER, self.spec("04", CHANGE))
        self.repo.stage("-A")
        self.assertClean(self.repo.run("--staged"))

    def test_retarget_preserves_prose_in_legacy_amended_by(self):
        old = "Amended by: 02（§接口）；早期人工记录"
        self.frozen = self.frozen.replace(OLD_LINK, old)
        self.repo.write(FROZEN, self.frozen)
        self.repo.commit("legacy backlink with prose")
        self.repo.write(FROZEN, self.frozen.replace(old, "Amended by: 03（§接口）；早期人工记录"))
        self.repo.write(PREVIOUS, self.spec("02"))
        self.repo.write(REPLACEMENT, self.spec("03", CHANGE))
        self.repo.stage("-A")
        self.assertClean(self.repo.run("--staged"))
