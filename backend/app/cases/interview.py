"""Asks callers for what a case still misses, and keeps what they answer."""

from dataclasses import dataclass, field
from typing import Any

from app.cases import thinking
from app.cases.desk import Desk


@dataclass
class ReadFile:
    """A caller's file and what it says."""

    id: str
    kind: str
    amount: int | None
    transfer_id: str | None
    summary: str


@dataclass
class Interview:
    desk: Desk
    message_ids: list[str]
    asked: dict[str, str] = field(default_factory=dict)  # what we asked for -> action id
    answers: dict[str, dict[str, Any]] = field(default_factory=dict)  # only real answers
    nothing: set[str] = field(default_factory=set)  # the caller doesn't have it
    later: set[str] = field(default_factory=set)
    files: list[ReadFile] = field(default_factory=list)

    async def ask(self, info: str, reason: str) -> None:
        if info in self.asked:
            return
        body = {"type": "ASK_CALLER", "info": info, "message_id": self.message_ids[0]}
        started = await self.desk.act(body)
        self.asked[info] = started.get("action_id", "")
        if "error" in started:
            self.nothing.add(info)
        await self.desk.note(
            "ASK", f"Asked the caller: {_words(info)}", reason=reason, ok="error" not in started
        )

    async def take(self, event: dict[str, Any]) -> bool:
        """Keep an answer. Returns whether the event was one of ours."""
        if event["kind"] == "ACTION_RESULT":
            info = next((i for i, a in self.asked.items() if a == event["action_id"]), None)
            if info is None:
                return False
            result = event["result"]
            if result["status"] == "AVAILABLE":
                await self._keep(info, result)
            else:
                (self.later if result["status"] == "LATER" else self.nothing).add(info)
                said = "will send it later" if result["status"] == "LATER" else "doesn't have it"
                await self.desk.note("ANSWER", f"{_words(info)}: the caller {said}")
            return True
        if event["kind"] == "CALLER_UPDATE" and event["message_id"] in self.message_ids:
            await self._keep(event["info"], event)
            return True
        return False

    async def read_files(self, attachments: list[dict[str, Any]]) -> None:
        for attachment in attachments:
            why = thinking.purpose("read file", self.desk.run, self.desk.case, self.message_ids[0])
            found = await thinking.read_file(why, self.desk.run, attachment["url"])
            if found is None:
                await self.desk.note("READ", f"Couldn't read {attachment['name']}", ok=False)
                continue
            self.files.append(
                ReadFile(
                    attachment["id"], found.kind, found.amount, found.transfer_id, found.summary
                )
            )
            await self.desk.note(
                "READ",
                f"Read the caller's file {attachment['name']}",
                reason=found.summary,
                evidence=[attachment["id"]],
                detail=found.model_dump(),
            )

    def waiting_for(self, info: str) -> bool:
        """Asked, and the answer isn't here yet."""
        return (
            info in self.asked
            and info not in self.answers
            and info not in self.nothing | (self.later)
        )

    @property
    def statements(self) -> list[str]:
        """Evidence ids of what the caller said, the story first."""
        first = ("HOW_IT_HAPPENED", "SOURCE_OF_MONEY")
        order = sorted(self.answers, key=lambda info: info not in first)
        return [self.answers[info]["evidence_id"] for info in order]

    @property
    def transfer_ids(self) -> list[str]:
        return [file.transfer_id for file in self.files if file.transfer_id]

    def as_claims(self) -> dict[str, Any]:
        return {
            "answers": {info: answer["text"] for info, answer in self.answers.items()},
            "could_not_give": sorted(self.nothing),
            "files": [
                {"kind": f.kind, "amount": f.amount, "transfer": f.transfer_id, "says": f.summary}
                for f in self.files
            ],
        }

    async def _keep(self, info: str, answer: dict[str, Any]) -> None:
        self.answers[info] = {"evidence_id": answer["evidence_id"], "text": answer["text"]}
        self.later.discard(info)
        await self.desk.note(
            "ANSWER",
            f"{_words(info)}: the caller answered",
            reason=answer["text"],
            evidence=[answer["evidence_id"]],
        )
        await self.read_files(answer.get("attachments", []))


def _words(info: str) -> str:
    return info.replace("_", " ").lower()
