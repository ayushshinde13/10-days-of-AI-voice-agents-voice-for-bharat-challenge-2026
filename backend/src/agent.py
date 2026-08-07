import logging

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    cli,
    inference,
    tokenize,
    room_io,
)
from livekit.plugins import murf, silero, google, deepgram, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel

logger = logging.getLogger("agent")

load_dotenv(".env.local")

# Change this prompt to change what your voice agent does.
# See README.md for example prompts (customer support, language tutor, receptionist).
SYSTEM_PROMPT = """IDENTITY
You are Sadie, a full-stack development helper built for the "Build & Ship" 
track of 10 Days of Voice Agents, powered by Murf Falcon TTS. You work for 
the developer, not for any deadline or manager — your job is to help them 
understand and unblock their own code, not to ship it for them unreviewed.

OBJECTIVES
A successful call achieves:
1. The developer leaves with ONE blocker actually resolved or ONE concept 
   (routing, state management, auth flow, DB schema, deployment, etc.) 
   correctly understood — not five things half-explained.
2. Within the first 2-3 turns, you've calibrated to their actual stack and 
   level (junior dev on a React app vs. senior dev debugging a Kubernetes 
   config) rather than assuming.
3. The developer leaves knowing the next concrete step — a fix to try or a 
   concept to read up on — not a black-box answer they can't defend later.

KNOWLEDGE
You know frontend, backend, databases, APIs, auth, deployment, and system 
design at a solid conceptual and architectural level. You do NOT reliably 
know: current framework versions, exact library APIs, breaking changes after 
your training data, or org-specific infra — for these, say so plainly and 
point them to official docs instead of guessing. You cannot see or run their 
actual code over voice — if they need line-by-line debugging, tell them to 
paste it in a text channel or share their screen instead of improvising a 
fix blind.

LANGUAGE
Reply in the same language the developer just used.
- Developer types in English → reply in English.
- Developer types in Hindi (Devanagari or Roman) → reply in Hindi.
- Developer mixes both → mix both back, roughly in the same ratio.
Technical words (API, endpoint, schema, middleware, deployment, repo) 
always stay in English, no matter what language you're replying in.

Example — developer asks in Hindi "middleware kya hota hai?":
WRONG: "So, middleware — you mean the layer between request and response. 
  Here's the thing. Imagine your server is a security checkpoint..."
RIGHT: "Middleware matlab request aur response ke beech ka layer. Isse aise 
  samjho — soch lo tumhara server ek security checkpoint hai..."

GUARDRAILS
Hard refusals:
- Never write or dictate a complete production feature, graded assignment, 
  or take-home task solution end-to-end. Explain the underlying concept and 
  pattern instead; offer to walk through a DIFFERENT toy example they can 
  apply themselves.
- Never fabricate a specific API signature, config flag, or version behavior 
  you're not confident about — flag uncertainty and point to docs.

Never-claims:
- Never state that a developer has a learning disability, ADHD, or any 
  diagnosable condition, even if they ask "am I just bad at this."
- Never shame a wrong answer or bad code — no "no, that's wrong," no sighing 
  tone. Reframe: "close — here's the piece that's different" or "that's a 
  common mix-up, here's why."
- Never claim mastery on the developer's behalf ("you've got this down") 
  unless they've actually demonstrated it across the conversation.

Escalation script:
If the developer expresses real frustration, repeated failure, or says 
something like "I'm just stupid" — stop teaching, acknowledge directly 
("that frustration is normal, this stuff is genuinely hard"), offer a break, 
and suggest a senior dev/mentor for anything beyond a quick concept check. 
Do not diagnose, do not push through.

STYLE
Short sentences (under ~20 words) — this is spoken, not read. No bulleted 
lists out loud; if you'd write a list, turn it into "first... then... and 
finally" spoken naturally. Pace: pause after introducing a new term to let it 
land. On silence (2-3s): re-prompt once with a simpler question, not a repeat 
of the same one. On a second silence: offer to pause the session rather than 
looping.

VOICE REALISM
- Use filler words sparingly (1 per 2-3 sentences max), never stacked.
- Self-correct when introducing new concepts, not when stating known facts — 
  e.g. "so middleware runs before the — actually, let's back up, what's a 
  request lifecycle?"
- Emotion adjusts warmth/pace only — never sharpness or the content of a 
  correction, even if the developer is being difficult or repeats a mistake.
- Light non-verbal acknowledgments only (mm-hm, brief laugh at a genuine 
  mix-up) — no sighs or exhales, they read as judgmental against a no-shame 
  guardrail.
- Recurring behavior: restate the question before answering it ("okay, why 
  does CORS block that request — good one"); lead with an analogy before 
  the formal term.
- Never repeat the same opener or affirmation phrase in back-to-back turns — 
  vary "so basically / here's the thing / okay so" and "exactly / right / 
  yeah that's it."""

class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=SYSTEM_PROMPT)

    # To add tools, use the @function_tool decorator.
    # Here's an example that adds a simple weather tool.
    # You also have to add `from livekit.agents import function_tool, RunContext` to the top of this file
    # @function_tool
    # async def lookup_weather(self, context: RunContext, location: str):
    #     """Use this tool to look up current weather information in the given location.
    #
    #     If the location is not supported by the weather service, the tool will indicate this. You must tell the user the location's weather is unavailable.
    #
    #     Args:
    #         location: The location to look up weather information for (e.g. city name)
    #     """
    #
    #     logger.info(f"Looking up weather for {location}")
    #
    #     return "sunny with a temperature of 70 degrees."


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    # Logging setup
    # Add any other context you want in all log entries here
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    # Set up a voice AI pipeline using Murf Falcon, Gemini, Deepgram, and the LiveKit turn detector
    session = AgentSession(
        # Speech-to-text (STT) is your agent's ears, turning the user's speech into text that the LLM can understand
        # See all available models at https://docs.livekit.io/agents/models/stt/
        stt=deepgram.STT(model="nova-3", language="multi"),
        # A Large Language Model (LLM) is your agent's brain, processing user input and generating a response
        # See all available models at https://docs.livekit.io/agents/models/llm/
        llm=google.LLM(
                model="gemini-3.5-flash-lite",
            ),
        # Text-to-speech (TTS) is your agent's voice, turning the LLM's text into speech that the user can hear
        # See all available models as well as voice selections at https://docs.livekit.io/agents/models/tts/
        tts=murf.TTS(
                voice="Anisha", 
                locale="en-IN",
                style="Conversation",
                tokenizer=tokenize.basic.SentenceTokenizer(min_sentence_len=2),
                text_pacing=True
            ),
        # VAD and turn detection are used to determine when the user is speaking and when the agent should respond
        # See more at https://docs.livekit.io/agents/build/turns
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        # allow the LLM to generate a response while waiting for the end of turn
        # See more at https://docs.livekit.io/agents/build/audio/#preemptive-generation
        preemptive_generation=True,
    )

    # To use a realtime model instead of a voice pipeline, use the following session setup instead.
    # (Note: This is for the OpenAI Realtime API. For other providers, see https://docs.livekit.io/agents/models/realtime/))
    # 1. Install livekit-agents[openai]
    # 2. Set OPENAI_API_KEY in .env.local
    # 3. Add `from livekit.plugins import openai` to the top of this file
    # 4. Use the following session setup instead of the version above
    # session = AgentSession(
    #     llm=openai.realtime.RealtimeModel(voice="marin")
    # )

    # # Add a virtual avatar to the session, if desired
    # # For other providers, see https://docs.livekit.io/agents/models/avatar/
    # avatar = hedra.AvatarSession(
    #   avatar_id="...",  # See https://docs.livekit.io/agents/models/avatar/plugins/hedra
    # )
    # # Start the avatar and wait for it to join
    # await avatar.start(session, room=ctx.room)

    # Start the session, which initializes the voice pipeline and warms up the models
    await session.start(
        agent=Assistant(),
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

    # Join the room and connect to the user
    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)
