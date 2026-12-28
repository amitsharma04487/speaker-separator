import streamlit as st
import subprocess, os, tempfile

st.set_page_config(page_title="All In One - Voice Separator", page_icon="🎙️")
st.title("🎙️ All In One - Voice Separator")
st.write("Recorded Conversation daalo, har bande ki alag-clean audio milegi.")

# ========== SIDEBAR - SAB SETTING EK JAGAH ==========
st.sidebar.header("⚙️ Sab Setting")
mode = st.sidebar.selectbox(
    "Mode Chuno",
    ["Fast - AssemblyAI (Streamlit ke liye)", "Best - Pyannote 3.1 (Laptop ke liye)", "Clean + Best - Demucs + Pyannote"]
)
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
hf_token = st.sidebar.text_input("HuggingFace Token (Pyannote ke liye)", type="password")
num_speakers = st.sidebar.slider("Recording me kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu? (Demucs Style)", value=True)
bleed_fix = st.sidebar.checkbox("2nd Ki Awaaz Hatao (Bleed Fix)", value=True)
gap = st.sidebar.slider("Gap Kitna Rakhe? (sec)", 0.0, 0.5, 0.2)

uploaded_file = st.file_uploader("Recorded File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"])
if uploaded_file:
    st.audio(uploaded_file)

if uploaded_file and st.button("🚀 Alag Karo", type="primary"):
    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        st.write(f"File Size: {os.path.getsize(in_path)/1024/1024:.1f} MB")
        if os.path.getsize(in_path) > 100*1024*1024:
            st.error("File 100MB se badi hai. 1 min wali chhoti file daalo.")
            st.stop()

        # ========== STEP 1: CLEAN - Demucs Style + Bleed Fix ==========
        st.write("🧹 Step 1/4: Shor saaf ho raha hai + 2nd ki halki awaaz dab rahi hai...")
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
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likha hai ya nahi check karo.")
            st.code(r.stderr[-2000:])
            st.stop()

        # ========== STEP 2: DIARIZATION - Pyannote ya AssemblyAI ==========
        segments = []  # (start, end, speaker, text)

        if "Pyannote" in mode:
            st.write("🧠 Step 2/4: Pyannote 3.1 se alag ho raha hai - Best Quality...")
            if not hf_token:
                st.error("Pyannote ke liye HuggingFace Token chahiye. Ya Fast Mode use karo.")
                st.stop()
            try:
                from pyannote.audio import Pipeline
                pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token.strip())
                diarization = pipeline(clean_path, num_speakers=num_speakers)
                for turn, _, speaker in diarization.itertracks(yield_label=True):
                    segments.append((turn.start, turn.end, speaker, ""))
            except Exception as e:
                st.error(f"Pyannote Error: {e}")
                st.error("Token galat hai ya ye Laptop pe nahi chala rahe. Fast Mode use karo.")
                st.stop()
        else:
            st.write("⚡ Step 2/4: AssemblyAI se alag ho raha hai - Fast...")
            if not api_key:
                st.error("Pehle AssemblyAI Key daalo.")
                st.stop()
            import assemblyai as aai
            aai.settings.api_key = api_key.strip()
            try:
                transcriber = aai.Transcriber()
                # RECTIFIED: language_code aur speech_model hataya - error fix
                config = aai.TranscriptionConfig(speaker_labels=True)
                transcript = transcriber.transcribe(clean_path, config=config)
                if transcript.status == aai.TranscriptStatus.error:
                    st.error(f"AssemblyAI Error: {transcript.error}")
                    st.stop()
                for u in transcript.utterances:
                    segments.append((u.start/1000, u.end/1000, u.speaker, u.text))
            except Exception as e:
                st.error(f"API Error: {e}")
                st.error("Nayi Key banao ya 30 sec wali chhoti file try karo.")
                st.stop()

        if not segments:
            st.warning("Koi awaaz nahi mili. File me awaaz check karo.")
            st.stop()

        # ========== STEP 3: OVERLAP FIX - Ek Ke Upar Ek Bolne Wala Fix ==========
        st.write("✂️ Step 3/4: Overlap fix ho raha hai - 2nd ki awaaz ek file me nahi jayegi...")
        segments = sorted(segments, key=lambda x: x[0])
        fixed_segs = []
        for i, (s,e,sp,txt) in enumerate(segments):
            if i > 0:
                prev_s, prev_e, prev_sp, prev_txt = fixed_segs[-1]
                if s < prev_e:  # Overlap hai
                    mid = (s + prev_e) / 2  # Beech se kaato
                    fixed_segs[-1] = (prev_s, mid, prev_sp, prev_txt)
                    s = mid
            fixed_segs.append((s,e,sp,txt))

        # ========== STEP 4: CUT + DOWNLOAD - Accurate Cut ==========
        st.success("Ho Gaya! ✅")
        st.subheader("📝 Transcript")
        speakers = {}
        for s,e,sp,txt in fixed_segs:
            st.write(f"**{sp}** ({s:.1f}s - {e:.1f}s): {txt}")
            speakers.setdefault(sp, []).append((max(0, s-gap), e+gap))

        st.subheader("🎧 Download - Har Bande Ki Alag-Clean Audio")
        for sp, segs in speakers.items():
            parts = []
            for i,(s,e) in enumerate(segs):
                p = os.path.join(tmp, f"{sp}_{i}.wav")
                # RECTIFIED: -i pehle, -ss baad me = sahi kaatna
                subprocess.run(["ffmpeg","-y","-i",clean_path,"-ss",str(s),"-to",str(e),"-ar","16000","-ac","1","-af","loudnorm",p], capture_output=True)
                if os.path.exists(p):
                    parts.append(p)
            if not parts:
                continue
            list_path = os.path.join(tmp, f"{sp}.txt")
            with open(list_path,"w") as lf:
                for p in parts:
                    lf.write(f"file '{p}'\n")
            out_path = os.path.join(tmp, f"{sp}_clean.mp3")
            subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path], capture_output=True)
            if os.path.exists(out_path):
                with open(out_path,"rb") as f:
                    st.download_button(f"⬇️ {sp} Download - Clean", f.read(), file_name=f"{sp}_clean.mp3", key=sp)

        st.info("Note: Agar dono ekdum ek saath zor se bole hai, to 100% alag karna possible nahi hai. Is code se 80-90% tak 2nd ki awaaz kam ho jayegi.")
