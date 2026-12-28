import streamlit as st
import subprocess, os, tempfile

st.set_page_config(page_title="Voice Separator - Final", page_icon="🎙️")
st.title("🎙️ Voice Separator - Final")

# RECTIFIED: Download ko session me save karenge, taaki gayab na ho
if "downloads" not in st.session_state:
    st.session_state.downloads = {}
if "transcript_text" not in st.session_state:
    st.session_state.transcript_text = []

# ---------- SIDEBAR ----------
st.sidebar.header("⚙️ Setting")
mode = st.sidebar.selectbox("Mode Chuno", ["Fast - AssemblyAI (Streamlit)", "Best - Pyannote 3.1 (Laptop)"])
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
hf_token = st.sidebar.text_input("HuggingFace Token (Pyannote ke liye)", type="password")
num_speakers = st.sidebar.slider("Kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu?", value=True)
bleed_fix = st.sidebar.checkbox("2nd Ki Awaaz Hatao?", value=True)

uploaded_file = st.file_uploader("Recorded File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"])
if uploaded_file:
    st.audio(uploaded_file)

if uploaded_file and st.button("🚀 Alag Karo", type="primary"):
    # Naya kaam shuru karte hi purana download saaf karo
    st.session_state.downloads = {}
    st.session_state.transcript_text = []

    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        # STEP 1: CLEAN
        st.write("🧹 Step 1/4: Shor saaf ho raha hai...")
        clean_path = os.path.join(tmp, "clean.wav")
        if clean_audio and bleed_fix:
            filt = "highpass=f=100,afftdn=nf=-25,loudnorm,volume=1.2"
        elif clean_audio:
            filt = "highpass=f=80,loudnorm"
        elif bleed_fix:
            filt = "afftdn=nf=-25,loudnorm"
        else:
            filt = "loudnorm"
        r = subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1","-af",filt,clean_path], capture_output=True, text=True)
        if not os.path.exists(clean_path):
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likho.")
            st.stop()

        # STEP 2: DIARIZATION
        segments = []
        if "Pyannote" in mode:
            st.write("🧠 Step 2/4: Pyannote 3.1 se alag ho raha hai...")
            if not hf_token:
                st.error("Pyannote ke liye HuggingFace Token chahiye. Fast Mode use karo.")
                st.stop()
            try:
                from pyannote.audio import Pipeline
                pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token.strip())
                diarization = pipeline(clean_path, num_speakers=num_speakers)
                for turn, _, speaker in diarization.itertracks(yield_label=True):
                    segments.append((turn.start, turn.end, speaker, ""))
            except Exception as e:
                st.error(f"Pyannote Error: {e}")
                st.stop()
        else:
            st.write("⚡ Step 2/4: AssemblyAI se alag ho raha hai...")
            if not api_key:
                st.error("Pehle AssemblyAI Key daalo.")
                st.stop()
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

        # STEP 3: OVERLAP FIX
        st.write("✂️ Step 3/4: Overlap fix ho raha hai...")
        segments = sorted(segments, key=lambda x: x[0])
        fixed_segs = []
        for i, (s,e,sp,txt) in enumerate(segments):
            if i > 0:
                prev_s, prev_e, prev_sp, prev_txt = fixed_segs[-1]
                if s < prev_e:
                    mid = (s + prev_e) / 2
                    fixed_segs[-1] = (prev_s, mid, prev_sp, prev_txt)
                    s = mid
            fixed_segs.append((s,e,sp,txt))

        # STEP 4: EXACT CUT + SESSION ME SAVE
        st.write("✂️ Step 4/4: Exact cut ho raha hai...")
        speakers = {}
        for s,e,sp,txt in fixed_segs:
            st.session_state.transcript_text.append((sp, s, e, txt))
            speakers.setdefault(sp, []).append((s, e))

        for sp, segs in speakers.items():
            parts = []
            for i,(s,e) in enumerate(segs):
                p = os.path.join(tmp, f"{sp}_{i}.wav")
                subprocess.run(["ffmpeg","-y","-ss",str(s),"-to",str(e),"-i",clean_path,"-ar","16000","-ac","1",p], capture_output=True)
                if os.path.exists(p):
                    parts.append(p)
            if not parts:
                continue
            list_path = os.path.join(tmp, f"{sp}.txt")
            with open(list_path,"w") as lf:
                for p in parts:
                    lf.write(f"file '{p}'\n")
            out_path = os.path.join(tmp, f"{sp}_final.mp3")
            subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path], capture_output=True)
            if os.path.exists(out_path):
                with open(out_path,"rb") as f:
                    # RECTIFIED: File ko session me save kiya, temp delete hone se pehle
                    st.session_state.downloads[sp] = f.read()

        st.success("Ho Gaya! ✅ Neeche se download karo.")

# ---------- TRANSCRIPT + DOWNLOAD - YE TEMP KE BAHAR HAI, ISLIYE GAYAB NAHI HOGA ----------
if st.session_state.transcript_text:
    st.subheader("📝 Transcript")
    for sp, s, e, txt in st.session_state.transcript_text:
        st.write(f"**{sp}** ({s:.1f}s - {e:.1f}s): {txt}")

if st.session_state.downloads:
    st.subheader("⬇️ Download - Ye Gayab Nahi Hoga")
    for sp, data in st.session_state.downloads.items():
        st.download_button(f"⬇️ {sp} Download", data, file_name=f"{sp}_final.mp3", key=f"dl_{sp}")
    st.success("Upar wale button se download karo, page reload pe bhi rahega.")
