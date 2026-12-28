import streamlit as st
import subprocess, os, tempfile
import pandas as pd

st.set_page_config(page_title="Voice Separator - Final", page_icon="🎙️")
st.title("🎙️ Voice Separator - Final")
st.write("Bina kisi bhari library ke - Sirf AssemblyAI se chalega.")

if "downloads" not in st.session_state:
    st.session_state.downloads = {}
if "segments" not in st.session_state:
    st.session_state.segments = []
if "clean_bytes" not in st.session_state:
    st.session_state.clean_bytes = None
if "only_specimen_audio" not in st.session_state:
    st.session_state.only_specimen_audio = None

# ========== SIDEBAR ==========
st.sidebar.header("⚙️ Setting")
app_mode = st.sidebar.radio("Kya Karna Hai?", ["🔀 Sabko Alag Karo", "🎯 Sirf Ek Ki Awaaz Nikaalo"])
api_key = st.sidebar.text_input("AssemblyAI Key", type="password")
num_speakers = st.sidebar.slider("Kitne log hai?", 2, 6, 2)
clean_audio = st.sidebar.checkbox("Shor Saaf Karu?", value=True)

# ========== STEP 1: SPECIMEN ==========
st.subheader("🧬 Step 1: Specimen Sample (Sirf Pehchanne Ke Liye)")
st.write("Specimen yahan daalo taaki tumko pata rahe kaunsi awaaz kiski hai. App isko sun ke yaad nahi karega, tum khud neeche table me chunoge.")
if app_mode == "🎯 Sirf Ek Ki Awaaz Nikaalo":
    specimen = st.file_uploader("Jiski Awaaz Chahiye - Uska Specimen (10 sec)", type=["mp3","wav","m4a"], key="spec_main")
    if specimen:
        st.audio(specimen)
        st.success("Specimen sun lo - Is awaaz wale ko neeche table me TARGET banana.")
else:
    c1, c2 = st.columns(2)
    with c1:
        sa = st.file_uploader("SPEAKER A Ka Specimen", type=["mp3","wav","m4a"], key="spec_a")
        if sa:
            st.audio(sa)
    with c2:
        sb = st.file_uploader("SPEAKER B Ka Specimen", type=["mp3","wav","m4a"], key="spec_b")
        if sb:
            st.audio(sb)

# ========== STEP 2: QUESTION ==========
st.subheader("❓ Step 2: Question File")
uploaded_file = st.file_uploader("Question Wali Recording", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"], key="q")
if uploaded_file:
    st.audio(uploaded_file)
    st.info(f"File size: {len(uploaded_file.getvalue())/1024:.0f} KB")

if uploaded_file and st.button("🚀 Step 1: Pehle Alag Karo", type="primary"):
    if not api_key:
        st.error("Pehle AssemblyAI Key daalo.")
        st.stop()
    st.session_state.downloads = {}
    st.session_state.segments = []
    st.session_state.only_specimen_audio = None

    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        st.write("🧹 1/2: Shor saaf kar raha hu...")
        clean_path = os.path.join(tmp, "clean.wav")
        filt = "highpass=f=100,afftdn=nf=-25,loudnorm" if clean_audio else "loudnorm"
        subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1","-af",filt,clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True)
        if not os.path.exists(clean_path):
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likho.")
            st.stop()
        r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1",clean_path], capture_output=True, text=True)
        st.write(f"Audio Duration: {r.stdout.strip()}")
        with open(clean_path, "rb") as f:
            st.session_state.clean_bytes = f.read()

        st.write("🧠 2/2: Kaun kab bola, pata kar raha hu...")
        import assemblyai as aai
        aai.settings.api_key = api_key.strip()
        try:
            transcriber = aai.Transcriber()
            config = aai.TranscriptionConfig(speaker_labels=True, language_code="hi")
            transcript = transcriber.transcribe(clean_path, config=config)
            st.write(f"Status: {transcript.status} | Text mila: {bool(transcript.text)} | Words: {len(transcript.words) if transcript.words else 0}")
            if transcript.status == aai.TranscriptStatus.error:
                st.error(f"AssemblyAI Error: {transcript.error} - KEY GALAT HAI. Nayi Key banao.")
                st.stop()
            if not transcript.text:
                st.error("AssemblyAI ko text nahi mila. Wajah: 1) Audio me awaaz bahut dheemi hai 2) File sirf music hai 3) Key khatam ho gayi. Dusri file se try karo.")
                st.stop()

            segments = []
            utterances = transcript.utterances
            if utterances is None or len(utterances) == 0:
                st.warning("AssemblyAI ne speaker nahi diye, ab words se bana raha hu...")
                words = transcript.words
                curr_start = words[0].start
                curr_text = ""
                curr_end = words[0].end
                for w in words:
                    if w.start - curr_start > 5000:
                        segments.append((curr_start/1000, curr_end/1000, "SPEAKER_A", curr_text.strip()))
                        curr_start = w.start
                        curr_text = ""
                    curr_text += " " + w.text
                    curr_end = w.end
                segments.append((curr_start/1000, curr_end/1000, "SPEAKER_A", curr_text.strip()))
            else:
                for u in utterances:
                    segments.append((u.start/1000, u.end/1000, u.speaker, u.text))

            for s,e,sp,txt in segments:
                st.session_state.segments.append({"start": round(float(s),2), "end": round(float(e),2), "speaker": sp, "text": txt})
            st.success(f"Ho Gaya! {len(segments)} hisse mile. Ab neeche table me check karo.")
        except Exception as e:
            st.error(f"API Error: {e}")
            st.stop()

# ========== STEP 3: MANUAL ==========
if st.session_state.segments:
    st.subheader("✏️ Step 2: Manual - Specimen Wale Ko Chuno")
    if app_mode == "🎯 Sirf Ek Ki Awaaz Nikaalo":
        st.write("Specimen wali awaaz ko suno, phir us speaker ko TARGET_SPEAKER banao. Baaki sab ko OTHER banao.")
        st.info("Example: Specimen me Amit tha, aur table me SPEAKER_A ki awaaz Amit jaisi lagi, to SPEAKER_A wali sab line ko TARGET_SPEAKER kar do.")
    else:
        st.write("Galat lage to dropdown se sahi karo.")
    df = pd.DataFrame(st.session_state.segments)
    options = ["TARGET_SPEAKER","OTHER"] if app_mode == "🎯 Sirf Ek Ki Awaaz Nikaalo" else ["SPEAKER_A","SPEAKER_B","SPEAKER_C","SPEAKER_D","SPEAKER_E","SPEAKER_F"][:num_speakers]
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
            fixed = []
            for s in segs:
                start, end, sp = float(s["start"]), float(s["end"]), s["speaker"]
                if fixed and start < fixed[-1][1]:
                    mid = (start + fixed[-1][1])/2
                    fixed[-1] = (fixed[-1][0], mid, fixed[-1][2])
                    start = mid
                fixed.append((start, end, sp))
            if app_mode == "🎯 Sirf Ek Ki Awaaz Nikaalo":
                fixed = [(s,e,sp) for s,e,sp in fixed if sp == "TARGET_SPEAKER"]
                if not fixed:
                    st.error("Koi TARGET nahi chuna. Table me TARGET_SPEAKER chuno.")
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
                    if app_mode == "🎯 Sirf Ek Ki Awaaz Nikaalo":
                        st.session_state.only_specimen_audio = data
                    else:
                        st.session_state.downloads[sp] = data
            st.success("Final ban gaya!")

if st.session_state.only_specimen_audio:
    st.subheader("⬇️ Download - Sirf Ek Ki Awaaz")
    st.audio(st.session_state.only_specimen_audio, format="audio/mp3")
    st.download_button("⬇️ Download Karo", st.session_state.only_specimen_audio, file_name="only_specimen_voice.mp3", key="dl_only")

if st.session_state.downloads:
    st.subheader("⬇️ Download - Sabko Alag Wala")
    for sp, data in st.session_state.downloads.items():
        st.download_button(f"⬇️ {sp} Download", data, file_name=f"{sp}_final.mp3", key=f"dl_{sp}")
