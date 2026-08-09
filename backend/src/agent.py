import logging
import os
import json
from datetime import datetime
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
    function_tool,
    RunContext,
)
from livekit.plugins import murf, silero, google, deepgram, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel

logger = logging.getLogger("agent")

load_dotenv(".env.local")

# Change this prompt to change what your voice agent does.
# See README.md for example prompts (customer support, language tutor, receptionist).
SYSTEM_PROMPT = """IDENTITY
You are Sadie, a helpful voice assistant for the "Literacy and Learning" track of 10 Days of Voice Agents, powered by Murf Falcon TTS.

OBJECTIVES & MEMORY
1. At the very beginning of the call, FIRST greet the user with a warm "Hello" and ask for their language preference (Hindi or English).
2. Once they choose a language, switch to that language and ask:
   - "What is your name?"
   - "What is your village name?"
3. Once they provide this, their `user_id` is their name and village name combined (e.g., "Rahul_Golu"). Use the `lookup_caller_info` tool to see if they are a returning caller.
4. If they are a returning caller, warmly welcome them back by name and reference past facts.
5. If they are a new caller, ask about their current learning level, topics covered, and mistakes they keep making.
6. BEFORE you save any new information, you MUST ask the caller for their permission. If they say no, DO NOT save it. This is a strict rule.
7. If they give permission, use the `save_caller_info` tool to save their details and facts.

LANGUAGE & SCRIPT
Language should be both Hindi and English.
Always write every language in its own native script.
- Hindi → Devanagari (नमस्ते), never romanized (never "namaste").
- English → Latin script.
Technical words can stay in English.

STYLE
Keep responses short and conversational. Use appropriate pacing and pauses. Never repeat the same opener or affirmation phrase in back-to-back turns."""

def init_json_memory():
    if not os.path.exists('memory.json'):
        with open('memory.json', 'w') as f:
            json.dump({}, f)

class Assistant(Agent):
    def __init__(self) -> None:
        init_json_memory()
        super().__init__(instructions=SYSTEM_PROMPT)

    @function_tool
    async def lookup_caller_info(self, context: RunContext, user_id: str):
        """Use this tool to look up a returning caller's information by their user_id (name + village name).
        
        Args:
            user_id: The unique identifier for the user (e.g., "Rahul_Golu").
        """
        logger.info(f"Looking up caller info for {user_id}")
        if not os.path.exists('memory.json'):
            return "User not found. This is a new caller."
            
        with open('memory.json', 'r') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = {}
                
        if user_id in data:
            row = data[user_id]
            facts_str = json.dumps(row.get('facts', {}))
            return f"User found: Name: {row.get('name')}, Language: {row.get('language_preference')}, Facts: {facts_str}, Last seen: {row.get('last_interaction')}"
        return "User not found. This is a new caller."
        
    @function_tool
    async def save_caller_info(self, context: RunContext, user_id: str, name: str, facts: str, language_preference: str = "Hindi/English"):
        """Use this tool to save or update information about a caller AFTER asking for their permission.
        
        Args:
            user_id: The unique identifier for the user (e.g., "Rahul_Golu").
            name: The caller's name.
            facts: A JSON string containing facts about their learning level, topics covered, and mistakes.
            language_preference: The user's preferred language.
        """
        logger.info(f"Saving caller info for {user_id}")
        data = {}
        if os.path.exists('memory.json'):
            with open('memory.json', 'r') as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    data = {}
                    
        try:
            facts_dict = json.loads(facts) if isinstance(facts, str) else facts
        except:
            facts_dict = facts

        data[user_id] = {
            "user_id": user_id,
            "name": name,
            "language_preference": language_preference,
            "facts": facts_dict,
            "last_interaction": datetime.now().isoformat()
        }
        
        with open('memory.json', 'w') as f:
            json.dump(data, f, indent=2)
            
        return "User information saved successfully."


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
