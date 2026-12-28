import streamlit as st
import assemblyai as aai
import subprocess, os, tempfile

st.set_page_config(page_title="Speaker Separator", page_icon="🎙️")
st.title("🎙️ Recorded Conversation - Awaaz Alag Karo")
st.write("Recorded conversation daalo, har bande ki alag audio milegi.")

# 1. API Key
api_key = st.text_input("Apni AssemblyAI Key Daalo", type="password")
if not api_key:
    st.info("Pehle upar API Key daalo, bina iske kaam nahi karega.")
    st.stop()

# 2. File Upload
uploaded_file = st.file_uploader(
    "Recorded File Chuno", 
    type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"]
)

# 3. Kitne log hai
num_speakers = st.slider("Recording me kitne log hai?", 2, 6, 2)
st.caption(f"Tumne {num_speakers} log select kiye hai.")

if uploaded_file:
    st.audio(uploaded_file, format="audio/mp3")

    if st.button("🚀 Alag Karo", type="primary"):
        aai.settings.api_key = api_key

        with tempfile.TemporaryDirectory() as tmp:
            # File save karo
            ext = uploaded_file.name.split(".")[-1].lower()
            in_path = os.path.join(tmp, f"input.{ext}")
            with open(in_path, "wb") as f:
                f.write(uploaded_file.getvalue())

            # File ko saaf karo - 16k Mono
            clean_path = os.path.join(tmp, "clean.wav")
            st.write("Audio saaf ho rahi hai...")
            result = subprocess.run(
                ["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path],
                capture_output=True, text=True
            )

            if not os.path.exists(clean_path):
                st.error("FFmpeg Error: Audio convert nahi hui.")
                st.error("packages.txt me 'ffmpeg' likha hai ya nahi, check karo.")
                st.code(result.stderr[-1000:])
                st.stop()

            # Transcribe karo
            with st.spinner("Alag ho rahi hai... 1-2 min ruko, page band mat karo"):
                try:
                    transcriber = aai.Transcriber()
                    config = aai.TranscriptionConfig(
                        speaker_labels=True,
                        speakers_expected=num_speakers,
                        language_code="hi"
                    )
                    transcript = transcriber.transcribe(clean_path, config=config)
                except Exception as e:
                    st.error(f"AssemblyAI Error: {e}")
                    st.stop()

            if transcript.status == aai.TranscriptStatus.error:
                st.error(f"AssemblyAI Error: {transcript.error}")
                st.stop()

            if not transcript.utterances:
                st.warning("Koi awaaz nahi mili. File me awaaz hai ya nahi check karo.")
                st.stop()

            st.success("Ho Gaya! ✅")

            # Transcript dikhao
            st.subheader("📝 Transcript")
            speakers = {}
            for u in transcript.utterances:
                st.write(f"**{u.speaker}** ({u.start/1000:.1f}s - {u.end/1000:.1f}s): {u.text}")
                # 0.2 sec gap taaki awaaz na kate
                s = max(0, u.start/1000 - 0.2)
                e = u.end/1000 + 0.2
                speakers.setdefault(u.speaker, []).append((s, e))

            # Har speaker ki alag audio banao
            st.subheader("🎧 Alag-Alag Audio Download Karo")
            for sp, segs in speakers.items():
                parts = []
                for i, (s, e) in enumerate(segs):
                    p = os.path.join(tmp, f"{sp}_{i}.wav")
                    # RECTIFIED: -i pehle, -ss baad me = sahi kaatna
                    subprocess.run(
                        ["ffmpeg","-y","-i",clean_path,"-ss",str(s),"-to",str(e),"-ar","16000","-ac","1",p],
                        capture_output=True
                    )
                    if os.path.exists(p):
                        parts.append(p)

                if not parts:
                    continue

                list_path = os.path.join(tmp, f"{sp}.txt")
                with open(list_path, "w") as lf:
                    for p in parts:
                        lf.write(f"file '{p}'\n")

                out_path = os.path.join(tmp, f"{sp}.mp3")
                subprocess.run(
                    ["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path],
                    capture_output=True
                )

                if os.path.exists(out_path):
                    with open(out_path, "rb") as f:
                        st.download_button(
                            f"⬇️ {sp} Ki Audio Download Karo",
                            f.read(),
                            file_name=f"{sp}.mp3",
                            key=sp
