import streamlit as st
import subprocess, os, tempfile
import pandas as pd

st.set_page_config(page_title="Voice Separator - Manual Fix", page_icon="🎙️")
st.title("🎙️ Voice Separator - Manual Correction Wala")
st.write("AI galat kare to tum khud sahi kar do, phir download karo.")

if "downloads" not in st.session_state:
    st.session_state.downloads = {}
if "segments" not in st.session_state:
    st.session_state.segments = []
if "clean_bytes" not in st.session_state:
    st.session_state.clean_bytes = None

# ---------- SIDEBAR ----------
st.sidebar.header("⚙️ Setting")
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
num_speakers = st.sidebar.slider("Kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu?", value=True)
bleed_fix = st.sidebar.checkbox("2nd Ki Awaaz Hatao?", value=True)

uploaded_file = st.file_uploader("Recorded File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"])
if uploaded_file:
    st.audio(uploaded_file)

# ---------- STEP 1: PEHLE ALAG KARO ----------
if uploaded_file and st.button("🚀 Step 1: Pehle Alag Karo", type="primary"):
    if not api_key:
        st.error("Pehle AssemblyAI Key daalo.")
        st.stop()
    import assemblyai as aai
    aai.settings.api_key = api_key.strip()
    st.session_state.downloads = {}
    st.session_state.segments = []

    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        st.write("🧹 Audio saaf ho rahi hai...")
        clean_path = os.path.join(tmp, "clean.wav")
        if clean_audio and bleed_fix:
            filt = "highpass=f=100,afftdn=nf=-25,loudnorm,volume=1.2"
        elif clean_audio:
            filt = "highpass=f=80,loudnorm"
        else:
            filt = "loudnorm"
        subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1","-af",filt,clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)

        # Clean wali file ko session me save karo taaki dobara kaat sake
        with open(clean_path, "rb") as f:
            st.session_state.clean_bytes = f.read()

        st.write("🧠 Transcript ban raha hai...")
        transcriber = aai.Transcriber()
        config = aai.TranscriptionConfig(speaker_labels=True)
        transcript = transcriber.transcribe(clean_path, config=config)
        if transcript.status == aai.TranscriptStatus.error:
            st.error(f"Error: {transcript.error}")
            st.stop()
        for u in transcript.utterances:
            st.session_state.segments.append({"start": u.start/1000, "end": u.end/1000, "speaker": u.speaker, "text": u.text})
        st.success("Ho Gaya! Ab neeche Manual Correction karo.")

# ---------- STEP 2: MANUAL CORRECTION - SABSE IMPORTANT ----------
if st.session_state.segments:
    st.subheader("✏️ Step 2: Manual Correction - Galat Speaker Ko Sahi Karo")
    st.write("Jahan speaker galat hai, wahan dropdown se sahi wala chuno. Phir neeche wala button dabao.")

    # Speaker list banao
    all_speakers = sorted(list(set([s["speaker"] for s in st.session_state.segments])))
    # Agar 2 se zyada chahiye to add karo
    for i in range(num_speakers):
        sp = f"SPEAKER_{chr(65+i)}"
        if sp not in all_speakers:
            all_speakers.append(sp)

    # Table banao - Edit karne wala
    df = pd.DataFrame(st.session_state.segments)
    # Start / End ko 1 decimal me dikhao
    df["start"] = df["start"].round(1)
    df["end"] = df["end"].round(1)

    edited_df = st.data_editor(
        df,
        column_config={
            "speaker": st.column_config.SelectboxColumn("Speaker (Yahan Badlo)", options=all_speakers, required=True),
            "start": st.column_config.NumberColumn("Start (sec)", disabled=True),
            "end": st.column_config.NumberColumn("End (sec)", disabled=True),
            "text": st.column_config.TextColumn("Kya Bola", disabled=True),
        },
        hide_index=True,
        use_container_width=True,
        key="correction_table"
    )

    # ---------- STEP 3: DOBARA ALAG KARO - CORRECTED WALA ----------
    if st.button("✅ Step 3: Corrected Wala Alag Karo - Ab Download Karo", type="primary"):
        st.session_state.downloads = {}
        with tempfile.TemporaryDirectory() as tmp:
            clean_path = os.path.join(tmp, "clean.wav")
            with open(clean_path, "wb") as f:
                f.write(st.session_state.clean_bytes)

            # Overlap fix - corrected wale pe
            segs = edited_df.to_dict("records")
            segs = sorted(segs, key=lambda x: x["start"])
            fixed = []
            for i,(s) in enumerate(segs):
                start, end, sp = float(s["start"]), float(s["end"]), s["speaker"]
                if i > 0 and start < fixed[-1][1]:
                    mid = (start + fixed[-1][1]) / 2
                    fixed[-1] = (fixed[-1][0], mid, fixed[-1][2])
                    start = mid
                fixed.append((start, end, sp))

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
                out_path = os.path.join(tmp, f"{sp}_corrected.mp3")
                subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path], capture_output=True)
                if os.path.exists(out_path):
                    with open(out_path,"rb") as f:
                        st.session_state.downloads[sp] = f.read()
            st.success("Corrected wala ban gaya! Neeche se download karo.")

# ---------- DOWNLOAD - GAYAB NAHI HOGA ----------
if st.session_state.downloads:
    st.subheader("⬇️ Download - Corrected Wala - Ye Gayab Nahi Hoga")
    for sp, data in st.session_state.downloads.items():
        st.download_button(f"⬇️ {sp} Download - Corrected", data, file_name=f"{sp}_corrected.mp3", key=f"dl_{sp}")
