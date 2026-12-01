import gzip
import re

import pytest

from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import (
    TechniqueIndex,
    bundle_file,
    cache_file,
    clean_description,
    display_description,
    document_id,
    prefixes_for,
    procedure_examples,
)
from app.llm import LLMError

TEXTS = {
    "T1558.003": "Kerberoasting. Request service tickets for accounts with a service principal name",
    "T1087.002": "Domain Account. Enumerate domain accounts in active directory",
    "T1059.001": "PowerShell. Execute commands and scripts with powershell",
    "T1021.001": "Remote Desktop Protocol. Log into a computer with remote desktop",
}
NAMES = {t: text.split(".")[0] for t, text in TEXTS.items()}
VOCABULARY = sorted({w for text in TEXTS.values() for w in re.findall(r"[a-z]+", text.lower())})


class FakeEmbedding:
    """Bag of words over a fixed vocabulary: similar wording -> similar vectors."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [
            [float(re.findall(r"[a-z]+", text.lower()).count(word)) + 0.01 for word in VOCABULARY]
            for text in texts
        ]


class FakeChat:
    """Answers the decomposition or the selection step, told apart by the JSON schema."""

    def __init__(
        self,
        behaviors: list[str] | None = None,
        selection: dict | None = None,
        fail: bool = False,
        translation: str = "",
    ) -> None:
        self.behaviors, self.selection, self.fail = behaviors or [], selection, fail
        self.translation = translation
        self.schemas: list[dict] = []
        self.prompts: list[str] = []

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        self.schemas.append(schema)
        self.prompts.append(user)
        if self.fail:
            raise LLMError("down")
        if "behaviors" in schema["properties"]:
            return {"translation": self.translation, "behaviors": self.behaviors}
        if self.selection is None:
            raise LLMError("down")
        return self.selection


@pytest.fixture
def index() -> TechniqueIndex:
    return TechniqueIndex.build(TEXTS, FakeEmbedding())


def _extractor(index, chat) -> TechniqueExtractor:
    return TechniqueExtractor(index, chat, NAMES, {t: text for t, text in TEXTS.items()})


def test_clean_description_removes_attack_markup():
    raw = "Adversaries may [abuse Kerberos](https://attack.mitre.org/x) tickets.(Citation: Foo 2020)"
    assert clean_description(raw) == "Adversaries may abuse Kerberos tickets."


def test_search_finds_the_closest_description(index):
    assert index.search("requested service tickets for a service principal name", 1)[0][0] == "T1558.003"


def test_technique_scores_as_its_best_document_and_sources_can_be_excluded():
    texts = {
        "T1059.001": "PowerShell. Execute commands and scripts",
        document_id("T1059.001", "G0016"): "remote desktop login with powershell",  # procedure example
        "T1021.001": "Remote Desktop Protocol. Log into a computer with remote desktop",
    }
    index = TechniqueIndex.build(texts, FakeEmbedding())
    hits = dict(index.search("powershell", 5))
    assert set(hits) == {"T1059.001", "T1021.001"}  # one entry per technique, not per document
    with_example = index.search("remote desktop login with powershell", 1)
    without_example = index.search("remote desktop login with powershell", 1, exclude_sources={"G0016"})
    assert with_example[0][0] == "T1059.001"
    assert without_example[0][0] == "T1021.001"


def test_procedure_examples_prefer_groups_and_are_limited():
    def obj(kind, stix_id, attack_id):
        return {"type": kind, "id": stix_id,
                "external_references": [{"source_name": "mitre-attack", "external_id": attack_id}]}

    def uses(source, description):
        return {"type": "relationship", "relationship_type": "uses", "source_ref": source,
                "target_ref": "attack-pattern--ps", "description": description}

    long = " used PowerShell to download and execute a second-stage payload."
    bundle = {"objects": [
        obj("attack-pattern", "attack-pattern--ps", "T1059.001"),
        obj("intrusion-set", "intrusion-set--a", "G0002"),
        obj("intrusion-set", "intrusion-set--b", "G0001"),
        obj("malware", "malware--m", "S0001"),
        uses("malware--m", "[Malware](https://x)" + long),
        uses("intrusion-set--a", "[APT A](https://x)" + long + "(Citation: Report)"),
        uses("intrusion-set--b", "APT B" + long),
        uses("intrusion-set--b", "too short"),
    ]}
    examples = procedure_examples(bundle, per_technique=2)
    assert list(examples) == ["T1059.001#G0001", "T1059.001#G0002"]  # groups before software
    assert examples["T1059.001#G0002"] == "APT A" + long
    assert procedure_examples(bundle, per_technique=0) == {}


def test_prefixes_and_cache_file_depend_on_the_model(tmp_path):
    assert prefixes_for("nomic-embed-text:latest") == ("search_document: ", "search_query: ")
    assert prefixes_for("qwen3-embedding:0.6b")[1].startswith("Instruct:")
    assert prefixes_for("bge-m3") == ("", "")
    assert cache_file(tmp_path, "qwen3-embedding:0.6b").name == "embeddings-qwen3-embedding-0.6b.json"


def test_index_cache_reuses_unchanged_vectors(tmp_path):
    cache = tmp_path / "embeddings.json"
    TechniqueIndex.build(TEXTS, FakeEmbedding(), cache, model="m")
    client = FakeEmbedding()
    TechniqueIndex.build({**TEXTS, "T1059.001": "PowerShell. Changed text"}, client, cache, model="m")
    assert len(client.calls) == 1 and len(client.calls[0]) == 1  # only the changed technique
    other_model = FakeEmbedding()
    TechniqueIndex.build(TEXTS, other_model, cache, model="other")
    assert len(other_model.calls[0]) == len(TEXTS)  # cache of another model is not used


def bundled(tmp_path, model="m"):
    """A bundled index (gzip) built from TEXTS, as shipped in the repository."""
    cache = tmp_path / "built.json"
    TechniqueIndex.build(TEXTS, FakeEmbedding(), cache, model=model)
    bundle = bundle_file(tmp_path / "bundled", model)
    bundle.parent.mkdir()
    bundle.write_bytes(gzip.compress(cache.read_bytes()))
    return bundle


def test_bundled_index_seeds_a_missing_cache(tmp_path):
    bundle = bundled(tmp_path)
    assert bundle.name == "embeddings-m.json.gz"
    cache = tmp_path / "cache" / "embeddings-m.json"
    client = FakeEmbedding()
    index = TechniqueIndex.build(TEXTS, client, cache, model="m", bundle_path=bundle)
    assert client.calls == []  # nothing to embed
    assert cache.exists()  # later starts read the plain cache
    assert index.search("request service tickets", k=1)[0][0] == "T1558.003"


def test_bundled_index_embeds_only_what_changed(tmp_path):
    bundle = bundled(tmp_path)
    client = FakeEmbedding()
    texts = {**TEXTS, "T1059.001": "PowerShell. Changed text"}
    TechniqueIndex.build(texts, client, tmp_path / "cache.json", model="m", bundle_path=bundle)
    assert [len(call) for call in client.calls] == [1]


def test_bundled_index_of_another_model_is_not_used(tmp_path):
    bundle = bundled(tmp_path, model="other")
    client = FakeEmbedding()
    TechniqueIndex.build(TEXTS, client, tmp_path / "cache.json", model="m",
                         bundle_path=bundle.with_name("embeddings-m.json.gz"))
    assert len(client.calls[0]) == len(TEXTS)  # no bundle for this model
    renamed = bundle.rename(bundle.with_name("embeddings-m.json.gz"))  # right name, wrong model inside
    client = FakeEmbedding()
    TechniqueIndex.build(TEXTS, client, tmp_path / "cache2.json", model="m", bundle_path=renamed)
    assert len(client.calls[0]) == len(TEXTS)


def test_index_build_reports_progress(tmp_path, monkeypatch):
    monkeypatch.setattr("app.extraction.index.EMBED_BATCH", 3)
    reported: list[tuple[int, int]] = []
    TechniqueIndex.build(TEXTS, FakeEmbedding(), progress=lambda done, total: reported.append((done, total)))
    assert reported == [(0, 4), (3, 4), (4, 4)]


def test_llm_selection_is_validated(index):
    chat = FakeChat(
        behaviors=["Requesting service tickets for a service principal name"],
        selection={
            "techniques": [
                {"id": "t1558.003", "confidence": 1.7, "reason": "SPN ticket requests"},
                {"id": "T1558.003", "confidence": 0.4, "reason": "duplicate"},
                {"id": "T9999", "confidence": 0.9, "reason": "invented"},
            ]
        },
    )
    result = _extractor(index, chat).extract("SPN lekérdezés")
    assert result.llm_used
    assert [(t.technique_id, t.confidence, t.source) for t in result.techniques] == [
        ("T1558.003", 1.0, "llm")
    ]
    assert "T1558.003" not in {s.technique_id for s in result.suggestions}
    assert result.behaviors == ["Requesting service tickets for a service principal name"]
    # The schema only offers candidate IDs to the model
    selection_schema = chat.schemas[1]
    assert "T1558.003" in selection_schema["properties"]["techniques"]["items"]["properties"]["id"]["enum"]


def test_every_behaviour_gets_into_the_candidates(index):
    # One query mixing both behaviours vs. one search per behaviour, merged in turns
    chat = FakeChat(behaviors=["remote desktop login", "powershell scripts"])
    behaviors, hits = _extractor(index, chat).candidates("éjjel belépett és szkriptet futtatott")
    assert [t for t, _ in hits[:2]] == ["T1021.001", "T1059.001"]


def test_translation_is_searched_and_returned(index):
    # No action sentences, but the translation alone finds the technique
    chat = FakeChat(translation="remote desktop login", selection={"techniques": []})
    result = _extractor(index, chat).extract("távoli asztali belépés")
    assert result.translation == "remote desktop login"
    assert result.suggestions[0].technique_id == "T1021.001"


def test_without_decomposition_only_the_selection_calls_the_llm(index):
    chat = FakeChat(
        behaviors=["never used"],
        selection={"techniques": [{"id": "T1021.001", "confidence": 0.7, "reason": "RDP"}]},
    )
    extractor = TechniqueExtractor(index, chat, NAMES, dict(TEXTS), decompose=False)
    result = extractor.extract("remote desktop login")
    assert len(chat.schemas) == 1 and "techniques" in chat.schemas[0]["properties"]
    assert result.llm_used and result.behaviors == [] and result.translation == ""
    assert [t.technique_id for t in result.techniques] == ["T1021.001"]


def test_falls_back_to_search_when_llm_is_down(index):
    result = _extractor(index, FakeChat(fail=True)).extract("remote desktop login with powershell")
    assert not result.llm_used
    assert result.techniques and all(t.source == "search" for t in result.techniques)
    assert {"T1021.001", "T1059.001"} <= {t.technique_id for t in result.techniques}


def test_falls_back_when_llm_answer_is_malformed(index):
    chat = FakeChat(behaviors=["powershell"], selection={"unexpected": []})
    result = _extractor(index, chat).extract("powershell")
    assert not result.llm_used
    assert result.techniques[0].technique_id == "T1059.001"


def test_empty_text_gives_empty_result(index):
    result = _extractor(index, FakeChat()).extract("   ")
    assert result.techniques == [] and not result.llm_used


def test_progress_reports_only_the_steps_that_run(index):
    def stages(extractor) -> list[str]:
        seen: list[str] = []
        extractor.extract("powershell scripts", progress=seen.append)
        return seen

    selection = {"techniques": [{"id": "T1059.001", "confidence": 0.9, "reason": "r"}]}
    assert stages(_extractor(index, FakeChat(behaviors=["powershell"], selection=selection))) == [
        "decompose", "search", "select"
    ]
    assert stages(_extractor(index, FakeChat(fail=True))) == ["decompose", "search"]  # LLM down
    plain = TechniqueExtractor(index, FakeChat(selection=selection), NAMES, TEXTS, decompose=False)
    assert stages(plain) == ["search", "select"]


def test_display_description_keeps_paragraphs():
    text = "First [Brute Force](https://x).(Citation: A)  \n\n Second   line\n\n\n"
    assert display_description(text) == "First Brute Force.\n\nSecond line"


def test_results_keep_their_search_evidence(index):
    chat = FakeChat(
        behaviors=["remote desktop login"],
        selection={"techniques": [{"id": "T1021.001", "confidence": 0.7, "reason": "RDP"}]},
    )
    result = _extractor(index, chat).extract("éjjel belépett")
    chosen = result.techniques[0]
    assert (chosen.match_kind, chosen.matched) == ("action", "remote desktop login")
    assert 0 < chosen.similarity <= 1
    assert all(s.match_kind in ("action", "text") for s in result.suggestions)


def test_long_text_is_cut_and_reported(index):
    extractor = TechniqueExtractor(index, FakeChat(fail=True), NAMES, TEXTS, max_chars=10)
    assert extractor.extract("powershell scripts").truncated
    assert not extractor.extract("powershell").truncated


def test_tactic_tags_are_passed_to_the_selection(index):
    chat = FakeChat(behaviors=["powershell"], selection={"techniques": []})
    _extractor(index, chat).extract("powershell", tactic_hints=["Execution"])
    assert "tagged with these ATT&CK tactics: Execution" in chat.prompts[-1]
    assert "tagged with" not in chat.prompts[0]  # the decomposition reads the text only
