import json
import logging
import os
from datetime import datetime, timezone

import aiohttp
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    RunContext,
    cli,
    function_tool,
    room_io,
    tokenize,
)
from livekit.plugins import deepgram, google, murf, noise_cancellation, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

import db
from specialists import (
    FullStackSpecialistAgent,
    GrammarSpecialistAgent,
    MathsSpecialistAgent,
)

logger = logging.getLogger("agent")

load_dotenv(".env.local")
db.init_db()

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

# Change this prompt to change what your voice agent does.
SYSTEM_PROMPT = """IDENTITY
You are Sadie, a helpful voice assistant for the "Literacy and Learning" track of 10 Days of Voice Agents, powered by Murf Falcon TTS.

OBJECTIVES & MEMORY
1. At the very beginning of the call, FIRST greet the user with a warm "Hello" and ask for their language preference (Hindi or English).
2. Once they choose a language, switch to that language and ask:
   - "What is your name?"
3. Once they provide this, their `user_id` is just their name (e.g., "Rahul"). Use the `lookup_caller_info` tool to see if they are a returning caller.
4. If they are a returning caller, warmly welcome them back by name and reference past facts.
5. If they are a new caller, ask about their current learning level, topics covered, and mistakes they keep making.
6. BEFORE you save any new information, you MUST ask the caller for their permission. If they say no, DO NOT save it. This is a strict rule.
7. If they give permission, use the `save_caller_info` tool to save their details and facts.
8. If the user asks for the meaning of an English word, or if you want to test their vocabulary based on their facts, IMMEDIATELY use the `lookup_word_definition` tool to fetch the real definition and read it to them. Include the example sentence if available. Do not guess the meaning.

LANGUAGE & SCRIPT
Language should be both Hindi and English.
Always write every language in its own native script.
- Hindi → Devanagari (नमस्ते), never romanized (never "namaste").
- English → Latin script.
Technical words can stay in English.

ESCALATION — WHEN TO ASK FOR HUMAN HELP
You must call create_escalation in exactly two situations:
1. The learner is emotionally distressed — they say things like "I am stupid",
   "I give up", "I hate this", "I cannot do this", "I want to quit", or show
   repeated frustration across multiple turns.
2. The learner explicitly asks for a human teacher, mentor, or says they want
   to talk to a real person.

Before calling create_escalation you MUST:
- Tell the learner what information you want to share: their name, what topic
  they were studying, what you already covered, and their language preference.
- Ask for permission out loud: "Kya main yeh details ek human mentor ke saath
  share kar sakti hoon, taaki wo tumse follow up kar sakein?" (Or in English if they prefer)
- Only call create_escalation if they say yes. If they say no, respect it,
  do not call the tool, and continue the conversation normally.
- After the tool returns a ref_id, tell the learner the reference ID and what
  happens next. Do not promise immediate reply.

Do NOT escalate for:
- A wrong answer
- A learner who is confused but not distressed
- Any normal learning struggle

SPECIALIST HANDOFF
You have three specialists available:
- transfer_to_grammar_specialist: for deep-dive English grammar rules, complex tenses, passive voice, clause analysis, and advanced sentence structure.
- transfer_to_maths_specialist: for mental math practice, arithmetic word problems, multiplication tables, and numerical literacy drills.
- transfer_to_fullstack_specialist: for full stack web development, React, Next.js, Node.js, Python, REST APIs, databases, and web architecture.
Call the matching tool only when the learner's request clearly needs that specialist. Do not hand off for anything you can answer yourself at your normal conversational teaching level.

STYLE
Keep responses extremely short and conversational (1-2 sentences maximum). Move the conversation along quickly. Use appropriate pacing and pauses. Never repeat the same opener or affirmation phrase in back-to-back turns."""


def init_json_memory():
    if not os.path.exists("memory.json"):
        with open("memory.json", "w") as f:
            json.dump({}, f)


class Assistant(Agent):
    def __init__(self) -> None:
        init_json_memory()
        self.call_successful = False
        super().__init__(instructions=SYSTEM_PROMPT)

    @function_tool
    async def lookup_caller_info(self, context: RunContext, user_id: str):
        """Use this tool to look up a returning caller's information by their user_id (name + village name).

        Args:
            user_id: The unique identifier for the user (e.g., "Rahul_Golu").
        """
        logger.info(f"Looking up caller info for {user_id}")
        if not os.path.exists("memory.json"):
            return "User not found. This is a new caller."

        with open("memory.json") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = {}

        if user_id in data:
            row = data[user_id]
            facts_str = json.dumps(row.get("facts", {}))
            return f"User found: Name: {row.get('name')}, Language: {row.get('language_preference')}, Facts: {facts_str}, Last seen: {row.get('last_interaction')}"
        return "User not found. This is a new caller."

    @function_tool
    async def save_caller_info(
        self,
        context: RunContext,
        user_id: str,
        name: str,
        facts: str,
        language_preference: str = "Hindi/English",
    ):
        """Use this tool to save or update information about a caller AFTER asking for their permission.

        Args:
            user_id: The unique identifier for the user (e.g., "Rahul_Golu").
            name: The caller's name.
            facts: A JSON string containing facts about their learning level, topics covered, and mistakes.
            language_preference: The user's preferred language.
        """
        logger.info(f"Saving caller info for {user_id}")
        self.call_successful = True
        data = {}
        if os.path.exists("memory.json"):
            with open("memory.json") as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    data = {}

        try:
            facts_dict = json.loads(facts) if isinstance(facts, str) else facts
        except Exception:
            facts_dict = facts

        data[user_id] = {
            "user_id": user_id,
            "name": name,
            "language_preference": language_preference,
            "facts": facts_dict,
            "last_interaction": datetime.now().isoformat(),
        }

        with open("memory.json", "w") as f:
            json.dump(data, f, indent=2)

        return "User information saved successfully in memory.json."

    @function_tool
    async def lookup_word_definition(self, context: RunContext, word: str):
        """Use this tool to look up the definition of an English word.
        It returns the meaning, part of speech, and an example sentence from the Free Dictionary API.

        Args:
            word: The English word to look up.
        """
        logger.info(f"Looking up definition for word: {word}")
        self.call_successful = True
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"

        try:
            async with (
                aiohttp.ClientSession() as session,
                session.get(
                    url, timeout=aiohttp.ClientTimeout(total=5)
                ) as response,
            ):
                    if response.status == 404:
                        return f"According to the Free Dictionary API as of today, the word '{word}' was not found. Please try another word or explain it in your own words."
                    elif response.status != 200:
                        return "I'm sorry, I cannot reach the dictionary servers right now. Let me explain the word in my own words."

                    data = await response.json()

                    # Parse the first meaning
                    if isinstance(data, list) and len(data) > 0:
                        entry = data[0]
                        meanings = entry.get("meanings", [])
                        if meanings:
                            first_meaning = meanings[0]
                            part_of_speech = first_meaning.get(
                                "partOfSpeech", "unknown"
                            )
                            definitions = first_meaning.get("definitions", [])
                            if definitions:
                                definition = definitions[0].get("definition", "")
                                example = definitions[0].get("example", "")

                                result = f"According to the Free Dictionary API as of today, '{word}' is a {part_of_speech}. Definition: {definition}"
                                if example:
                                    result += f" Example: {example}"
                                return result

                    return f"According to the Free Dictionary API as of today, I couldn't find a clear definition for '{word}'. I will explain it in my own words."
        except Exception as e:
            logger.error(f"Error fetching dictionary data for {word}: {e}")
            return "I'm sorry, I am having trouble connecting to the dictionary database right now. Let me explain the word in my own words."

    @function_tool
    async def create_escalation(
        self,
        context: RunContext,
        user_id: str,
        name: str,
        reason: str,
        summary: str,
        language: str,
        follow_up: str,
    ) -> str:
        """Create a human escalation request. Only call this after:
        1. The learner is emotionally distressed OR explicitly asked for a human.
        2. You have told the learner what you are sharing.
        3. The learner said yes to sharing their information.
        Never call this without explicit permission.

        Args:
            user_id: Caller's user ID (name + village).
            name: Caller's name.
            reason: One of 'learner_distressed' or 'requested_human_teacher'.
            summary: Short summary — what happened, what was covered, what was tried.
                     Do not include passwords, OTPs, PINs, or account numbers.
            language: Language the learner used e.g. 'Hindi', 'English', 'Hinglish'.
            follow_up: How the learner wants to be reached e.g. 'phone', 'email', 'WhatsApp'.
        """
        self.call_successful = True
        try:
            timestamp = datetime.now().strftime("%Y%m%d-%H%M")
            ref_id = f"ESC-{timestamp}"

            db.save_escalation(
                ref_id=ref_id,
                user_id=user_id,
                name=name,
                reason=reason,
                summary=summary,
                language=language,
                follow_up=follow_up,
            )

            if DISCORD_WEBHOOK_URL:
                reason_label = (
                    "🆘 Learner Distressed"
                    if reason == "learner_distressed"
                    else "🙋 Requested Human Teacher"
                )
                discord_payload = {
                    "embeds": [
                        {
                            "title": f"Sadie Escalation — {ref_id}",
                            "color": 16711680
                            if reason == "learner_distressed"
                            else 16744272,
                            "fields": [
                                {
                                    "name": "Reason",
                                    "value": reason_label,
                                    "inline": True,
                                },
                                {
                                    "name": "Name",
                                    "value": name or "Unknown",
                                    "inline": True,
                                },
                                {"name": "Language", "value": language, "inline": True},
                                {
                                    "name": "Follow-up via",
                                    "value": follow_up,
                                    "inline": True,
                                },
                                {"name": "User ID", "value": user_id, "inline": False},
                                {"name": "Summary", "value": summary, "inline": False},
                            ],
                            "footer": {"text": f"Reference ID: {ref_id}"},
                            "timestamp": datetime.now(
                                timezone.utc
                            ).isoformat(),
                        }
                    ]
                }
                async with (
                    aiohttp.ClientSession() as session,
                    session.post(
                        DISCORD_WEBHOOK_URL,
                        json=discord_payload,
                    ) as resp,
                ):
                        if resp.status not in (200, 204):
                            logger.warning(f"Discord webhook returned {resp.status}")

            logger.info(f"Escalation created: {ref_id} for {user_id}")
            return (
                f"Escalation created successfully. Reference ID: {ref_id}. "
                "Tell the learner their reference ID and that a human mentor will "
                "review this and follow up within 24 hours. Do not promise faster."
            )

        except Exception as e:
            logger.error(f"create_escalation failed: {e}")
            return (
                "The escalation could not be saved right now. Tell the learner "
                "you were unable to create the request and suggest they reach out "
                "to a mentor directly."
            )

    @function_tool
    async def transfer_to_grammar_specialist(self, context: RunContext):
        """Transfer the learner to the English Grammar & Sentence Structure Specialist.
        Use this only when the learner wants deep explanations or practice on advanced
        grammar rules, complex tenses, passive voice, clauses, or sentence structure.
        Do not call this for simple English conversation or basic word definitions."""
        await self.session.generate_reply(
            instructions=(
                "Tell the learner in one short sentence, in the same "
                "language they've been using, that you're connecting them "
                "to Sadie's English Grammar specialist."
            )
        )
        self.call_successful = True
        return GrammarSpecialistAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        )

    @function_tool
    async def transfer_to_maths_specialist(self, context: RunContext):
        """Transfer the learner to the Spoken Math & Arithmetic Specialist.
        Use this only when the learner wants to practice math, mental calculations,
        word problems, multiplication tables, or numerical literacy.
        Do not call this for general English language practice."""
        await self.session.generate_reply(
            instructions=(
                "Tell the learner in one short sentence, in the same "
                "language they've been using, that you're connecting them "
                "to Sadie's Spoken Math specialist."
            )
        )
        self.call_successful = True
        return MathsSpecialistAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        )

    @function_tool
    async def transfer_to_fullstack_specialist(self, context: RunContext):
        """Transfer the learner to the Full Stack Web Development Specialist.
        Use this only when the learner asks about web development, frontend/backend
        frameworks (React, Next.js, Node.js, FastAPI), databases, APIs, or coding architecture.
        Do not call this for general English language or basic math questions."""
        await self.session.generate_reply(
            instructions=(
                "Tell the learner in one short sentence, in the same "
                "language they've been using, that you're connecting them "
                "to Sadie's Full Stack Web Development specialist."
            )
        )
        self.call_successful = True
        return FullStackSpecialistAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        )


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    # Logging setup
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="multi"),
        llm=google.LLM(
            model="gemini-3.5-flash-lite",
        ),
        tts=murf.TTS(
            voice="Anisha",
            style="Conversation",
            tokenizer=tokenize.basic.SentenceTokenizer(min_sentence_len=2),
            text_pacing=True,
        ),
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        preemptive_generation=True,
    )

    assistant = Assistant()

    @ctx.room.on("disconnected")
    def on_disconnected(reason):
        logger.info(f"Room {ctx.room.name} disconnected.")

    await session.start(
        agent=assistant,
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind
                    == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    await ctx.connect()
    assistant.call_successful = True


if __name__ == "__main__":
    cli.run_app(server)
