import streamlit as st
import subprocess, os, tempfile

st.set_page_config(page_title="World Best Speaker Separator")
st.title("🎙️ World Best - Voice Separator")

st.sidebar.header("⚙️ Setting")
mode = st.sidebar.selectbox(
    "Mode Chuno",
    ["Fast - AssemblyAI (Streamlit)", "Best - Pyannote 3.1 (Laptop)"]
)
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
hf_token = st.sidebar.text_input("HuggingFace Token (Pyannote ke liye)", type="password")
num_speakers = st.sidebar.slider("Kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu?", value=True)

uploaded_file = st.file_uploader("Recorded File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"])

if uploaded_file and st.button("🚀 Alag Karo", type="primary"):
    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        # STEP 1: CLEAN - Demucs Style
        clean_path = os.path.join(tmp, "clean.wav")
        if clean_audio:
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1","-af","highpass=f=80, loudnorm",clean_path], capture_output=True)
            if not os.path.exists(clean_path):
                subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)
        else:
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)

        if not os.path.exists(clean_path):
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likho.")
            st.stop()

        # STEP 2: DIARIZATION
        segments = []

        if "Pyannote" in mode:
            st.write("🧠 Pyannote 3.1 se alag ho raha hai...")
            try:
                from pyannote.audio import Pipeline
                pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token)
                diarization = pipeline(clean_path, num_speakers=num_speakers)
                for turn, _, speaker in diarization.itertracks(yield_label=True):
                    segments.append((turn.start, turn.end, speaker, ""))
            except Exception as e:
                st.error(f"Pyannote Error: {e}")
                st.stop()
        else:
            st.write("⚡ AssemblyAI se alag ho raha hai...")
            import assemblyai as aai
            aai.settings.api_key = api_key.strip()
            try:
                transcriber = aai.Transcriber()
                config = aai.TranscriptionConfig(speaker_labels=True)
                transcript = transcriber.transcribe(clean_path, config=config)
                if transcript.status == aai.TranscriptStatus.error:
                    st.error(f"AssemblyAI Error: {transcript.error}")
                    st.stop()
                for u in transcript.utterances:
                    segments.append((u.start/1000, u.end/1000, u.speaker, u.text))
            except Exception as e:
                st.error(f"API Error: {e}")
                st.stop()

        if not segments:
            st.warning("Koi awaaz nahi mili.")
            st.stop()

        # STEP 3: CUT + DOWNLOAD
        st.success("Ho Gaya! ✅")
        st.subheader("📝 Transcript")
        speakers = {}
        for s,e,sp,txt in segments:
            st.write(f"**{sp}** ({s:.1f}s - {e:.1f}s): {txt}")
            speakers.setdefault(sp, []).append((max(0,s-0.2), e+0.2))

        st.subheader("🎧 Download")
        for sp, segs in speakers.items():
            parts = []
            for i,(s,e) in enumerate(segs):
                p = os.path.join(tmp, f"{sp}_{i}.wav")
                subprocess.run(["ffmpeg","-y","-i",clean_path,"-ss",str(s),"-to",str(e),"-ar","16000","-ac","1",p], capture_output=True)
                if os.path.exists(p):
                    parts.append(p)
            list_path = os.path.join(tmp, f"{sp}.txt")
            with open(list_path,"w") as lf:
                for p in parts:
                    lf.write(f"file '{p}'\n")
            out_path = os.path.join(tmp, f"{sp}.mp3")
            subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path], capture_output=True)
            if os.path.exists(out_path):
                with open(out_path,"rb") as f:
                    st.download_button(f"⬇️ {sp} Download", f.read(), file_name=f"{sp}.mp3", key=sp)
