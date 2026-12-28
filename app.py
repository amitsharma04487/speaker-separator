import streamlit as st
import subprocess, os, tempfile
import pandas as pd

st.set_page_config(page_title="Sab Kuch Combine - Voice Separator", page_icon="🎙️")
st.title("🎙️ Sab Kuch Combine - Voice Separator")
st.write("Ek hi app - Sabko alag karo ya sirf Specimen wale ko nikaalo.")

if "downloads" not in st.session_state:
    st.session_state.downloads = {}
if "segments" not in st.session_state:
    st.session_state.segments = []
if "clean_bytes" not in st.session_state:
    st.session_state.clean_bytes = None
if "only_specimen_audio" not in st.session_state:
    st.session_state.only_specimen_audio = None

# ========== SIDEBAR - SAB SETTING ==========
st.sidebar.header("⚙️ Setting")
app_mode = st.sidebar.radio("Kya Karna Hai?", ["🔀 Sabko Alag Karo", "🎯 Sirf Specimen Wali Nikaalo"])
engine = st.sidebar.selectbox("Engine", ["Fast - AssemblyAI (Streamlit)", "Best - Pyannote 3.1 (Laptop)"])
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
hf_token = st.sidebar.text_input("HuggingFace Token (Pyannote ke liye)", type="password")
num_speakers = st.sidebar.slider("Kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu? (Demucs Style)", value=True)
bleed_fix = st.sidebar.checkbox("2nd Ki Awaaz Hatao? (Bleed Fix)", value=True)
use_specimen = st.sidebar.checkbox("Specimen Se Refine Karu?", value=True)
threshold = st.sidebar.slider("Specimen Match Threshold", 0.0, 1.0, 0.5)
st.sidebar.caption("0.5 = Normal, 0.7 = Strict")

# ========== STEP 1: SPECIMEN ==========
st.subheader("🧬 Step 1: Specimen Sample")
if app_mode == "🎯 Sirf Specimen Wali Nikaalo":
    st.write("Jiski awaaz chahiye, uska 10 sec ka specimen do. Baaki sab mita dunga.")
    col1, col2 = st.columns(2)
    with col1:
        specimen_main = st.file_uploader("Jiski Awaaz Chahiye - Specimen", type=["mp3","wav","m4a"], key="spec_main")
        if specimen_main:
            st.audio(specimen_main)
            st.success("Main Specimen ✅")
    specimen_a = specimen_main
    specimen_b = None
else:
    st.write("Har bande ki 10 sec ki saaf awaaz daalo. Nahi hai to khaali chhod do.")
    col1, col2 = st.columns(2)
    with col1:
        specimen_a = st.file_uploader("SPEAKER A Ka Specimen", type=["mp3","wav","m4a"], key="spec_a")
        if specimen_a:
            st.audio(specimen_a)
            st.success("A ka Specimen ✅")
    with col2:
        specimen_b = st.file_uploader("SPEAKER B Ka Specimen", type=["mp3","wav","m4a"], key="spec_b")
        if specimen_b:
            st.audio(specimen_b)
            st.success("B ka Specimen ✅")
    specimen_main = specimen_a

# ========== STEP 2: QUESTION FILE ==========
st.subheader("❓ Step 2: Question File")
uploaded_file = st.file_uploader("Question Wali Recording", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"], key="q")
if uploaded_file:
    st.audio(uploaded_file)

# ========== STEP 3: PROCESS ==========
if uploaded_file and st.button("🚀 Step 1: Pehle Alag Karo", type="primary"):
    st.session_state.downloads = {}
    st.session_state.segments = []
    st.session_state.only_specimen_audio = None

    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        # CLEAN + BLEED FIX
        st.write("🧹 1/4: Shor saaf + Bleed Fix...")
        clean_path = os.path.join(tmp, "clean.wav")
        filt = "highpass=f=100,afftdn=nf=-25,loudnorm,volume=1.2" if (clean_audio and bleed_fix) else "highpass=f=80,loudnorm" if clean_audio else "afftdn=nf=-25,loudnorm" if bleed_fix else "loudnorm"
        subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1","-af",filt,clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likho.")
            st.stop()
        with open(clean_path, "rb") as f:
            st.session_state.clean_bytes = f.read()

        # SPECIMEN VOICEPRINT
        spec_emb_a = None
        spec_emb_b = None
        spec_emb_main = None
        classifier = None
        if use_specimen and (specimen_a or specimen_b):
            st.write("🧬 2/4: Specimen ka Voiceprint bana raha hu...")
            try:
                from speechbrain.inference import EncoderClassifier
                classifier = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb")
                def make_emb(file_obj, name):
                    p = os.path.join(tmp, f"{name}.wav")
                    with open(p, "wb") as f:
                        f.write(file_obj.getvalue())
                    pc = os.path.join(tmp, f"{name}_clean.wav")
                    subprocess.run(["ffmpeg","-y","-i",p,"-ar","16000","-ac","1",pc], capture_output=True)
                    return classifier.encode_batch(pc)
                if specimen_a:
                    spec_emb_a = make_emb(specimen_a, "spec_a")
                    spec_emb_main = spec_emb_a
                if specimen_b:
                    spec_emb_b = make_emb(specimen_b, "spec_b")
                st.success("Voiceprint ban gaya!")
            except Exception as e:
                st.warning(f"Specimen Embedding nahi chala ({e}), ab bina Specimen ke kar raha hu.")
                classifier = None

        # DIARIZATION
        st.write("🧠 3/4: Kaun kab bola, pata kar raha hu...")
        segments = []
        if "Pyannote" in engine:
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

        # SPECIMEN SE REFINE
        if classifier is not None and (spec_emb_a is not None or spec_emb_b is not None):
            st.write("🔍 4/4: Har hisse ko Specimen se mila raha hu...")
            import torch.nn.functional as F
            refined = []
            for s,e,sp,txt in segments:
                seg_path = os.path.join(tmp, "seg.wav")
                subprocess.run(["ffmpeg","-y","-ss",str(s),"-to",str(e),"-i",clean_path,"-ar","16000","-ac","1",seg_path], capture_output=True)
                if not os.path.exists(seg_path):
                    refined.append((s,e,sp,txt))
                    continue
                try:
                    seg_emb = classifier.encode_batch(seg_path)
                    if app_mode == "🎯 Sirf Specimen Wali Nikaalo":
                        sim = F.cosine_similarity(spec_emb_main.squeeze(0), seg_emb.squeeze(0), dim=0).item()
                        st.write(f"{sp} {s:.1f}s-{e:.1f}s -> Match {sim:.2f} {'✅ RAKHA' if sim > threshold else '❌ HATAYA'}")
                        if sim > threshold:
                            refined.append((s,e,"TARGET_SPEAKER",txt))
                    else:
                        sim_a = F.cosine_similarity(spec_emb_a.squeeze(0), seg_emb.squeeze(0), dim=0).item() if spec_emb_a is not None else -1
                        sim_b = F.cosine_similarity(spec_emb_b.squeeze(0), seg_emb.squeeze(0), dim=0).item() if spec_emb_b is not None else -1
                        if sim_a > threshold and sim_a > sim_b:
                            refined.append((s,e,"SPEAKER_A",txt))
                        elif sim_b > threshold and sim_b > sim_a:
                            refined.append((s,e,"SPEAKER_B",txt))
                        else:
                            refined.append((s,e,sp,txt))
                except:
                    refined.append((s,e,sp,txt))
            segments = refined

        # AGAR SIRF SPECIMEN MODE HAI AUR EMBEDDING NAHI CHALA - SPEAKER_A KO TARGET MAAN LO
        if app_mode == "🎯 Sirf Specimen Wali Nikaalo" and classifier is None:
            st.info("Embedding nahi chala, isliye SPEAKER_A ko Target maan raha hu. Neeche table me badal sakte ho.")
            segments = [(s,e,"TARGET_SPEAKER" if sp=="SPEAKER_A" else "OTHER",txt) for s,e,sp,txt in segments]

        for s,e,sp,txt in segments:
            st.session_state.segments.append({"start": round(float(s),2), "end": round(float(e),2), "speaker": sp, "text": txt})
        st.success("Ho Gaya! Ab neeche Manual me check karo.")

# ========== STEP 4: MANUAL + FINAL ==========
if st.session_state.segments:
    st.subheader("✏️ Step 2: Manual Correction")
    st.write("Galat lage to dropdown se sahi karo, phir Final dabao.")
    df = pd.DataFrame(st.session_state.segments)
    if app_mode == "🎯 Sirf Specimen Wali Nikaalo":
        options = ["TARGET_SPEAKER","OTHER"]
    else:
        options = ["SPEAKER_A","SPEAKER_B","SPEAKER_C","SPEAKER_D","SPEAKER_E","SPEAKER_F"][:num_speakers]
    edited_df = st.data_editor(df, column_config={"speaker": st.column_config.SelectboxColumn("Speaker (Yahan Badlo)", options=options, required=True), "start": st.column_config.NumberColumn("Start", disabled=True), "end": st.column_config.NumberColumn("End", disabled=True), "text": st.column_config.TextColumn("Kya Bola", disabled=True)}, hide_index=True, use_container_width=True, key="corr_table")

    if st.button("✅ Step 3: Final Alag Karo", type="primary"):
        st.session_state.downloads = {}
        st.session_state.only_specimen_audio = None
        with tempfile.TemporaryDirectory() as tmp:
            clean_path = os.path.join(tmp, "clean.wav")
            with open(clean_path, "wb") as f:
                f.write(st.session_state.clean_bytes)
            segs = edited_df.to_dict("records")
            segs = sorted(segs, key=lambda x: x["start"])
            # OVERLAP FIX
            fixed = []
            for s in segs:
                start, end, sp = float(s["start"]), float(s["end"]), s["speaker"]
                if fixed and start < fixed[-1][1]:
                    mid = (start + fixed[-1][1])/2
                    fixed[-1] = (fixed[-1][0], mid, fixed[-1][2])
                    start = mid
                fixed.append((start, end, sp))
            # SIRF SPECIMEN MODE ME - SIRF TARGET RAKHO, BAARI HATAO
            if app_mode == "🎯 Sirf Specimen Wali Nikaalo":
                fixed = [(s,e,sp) for s,e,sp in fixed if sp == "TARGET_SPEAKER"]
                if not fixed:
                    st.error("Koi hissa TARGET se match nahi hua. Threshold kam karo ya table me TARGET badhao.")
                    st.stop()
            speakers = {}
            for s,e,sp in fixed:
                speakers.setdefault(sp, []).append((s,e))
            for sp, parts_segs in speakers.items():
                parts = []
                for j,(s,e) in enumerate(parts_segs):
                    p = os.path.join(tmp, f"{sp}_{j}.wav")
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
                        data = f.read()
                    if app_mode == "🎯 Sirf Specimen Wali Nikaalo":
                        st.session_state.only_specimen_audio = data
                    else:
                        st.session_state.downloads[sp] = data
            st.success("Final ban gaya! Neeche se download karo.")

# ========== DOWNLOAD ==========
if st.session_state.only_specimen_audio:
    st.subheader("⬇️ Download - Sirf Specimen Wali Awaaz")
    st.audio(st.session_state.only_specimen_audio, format="audio/mp3")
    st.download_button("⬇️ Sirf Specimen Wali Download Karo", st.session_state.only_specimen_audio, file_name="only_specimen_voice.mp3", key="dl_only")

if st.session_state.downloads:
    st.subheader("⬇️ Download - Sabko Alag Wala")
    for sp, data in st.session_state.downloads.items():
        st.download_button(f"⬇️ {sp} Download", data, file_name=f"{sp}_final.mp3", key=f"dl_{sp}")
