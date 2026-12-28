        import streamlit as st
import assemblyai as aai
import subprocess, os, tempfile

st.set_page_config(page_title="Speaker Separator")
st.title("🎙️ Recorded Conversation - Awaaz Alag Karo")

api_key = st.text_input("Apni AssemblyAI Key Daalo", type="password")
if not api_key:
    st.info("Pehle API Key daalo.")
    st.stop()

uploaded_file = st.file_uploader("Recorded File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov"])
num_speakers = st.slider("Recording me kitne log hai?", 2, 6, 2)

if uploaded_file and st.button("🚀 Alag Karo", type="primary"):
    aai.settings.api_key = api_key.strip()

    with tempfile.TemporaryDirectory() as tmp:
        ext = uploaded_file.name.split(".")[-1].lower()
        in_path = os.path.join(tmp, f"input.{ext}")
        with open(in_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        st.write(f"File size: {os.path.getsize(in_path)/1024/1024:.1f} MB")
        if os.path.getsize(in_path) > 100*1024*1024:
            st.error("File 100MB se badi hai. Chhoti file daalo - 1 min wali.")
            st.stop()

        clean_path = os.path.join(tmp, "clean.wav")
        r = subprocess.run(["ffmpeg","-y","-i",in_path,"-ar","16000","-ac","1",clean_path], capture_output=True, text=True)
        if not os.path.exists(clean_path):
            st.error("FFmpeg Error. packages.txt me 'ffmpeg' likho.")
            st.code(r.stderr[-2000:])
            st.stop()

        with st.spinner("Alag ho rahi hai... 1-2 min ruko"):
            try:
                transcriber = aai.Transcriber()
                # RECTIFIED: language_code hata diya, speakers_expected hata diya
                # Ab AssemblyAI khud language aur speaker pehchanega
                config = aai.TranscriptionConfig(speaker_labels=True)
                transcript = transcriber.transcribe(clean_path, config=config)
            except Exception as e:
                st.error(f"API Error: {e}")
                st.error("1. Nayi API Key banao - AssemblyAI dashboard se")
                st.error("2. Free limit khatam ho gaya hai to naya account banao")
                st.stop()

        if transcript.status == aai.TranscriptStatus.error:
            st.error(f"AssemblyAI ne reject kiya: {transcript.error}")
            st.stop()

        if not transcript.utterances:
            st.warning("Koi awaaz nahi mili.")
            st.stop()

        st.success("Ho Gaya! ✅")
        speakers = {}
        for u in transcript.utterances:
            st.write(f"**{u.speaker}**: {u.text}")
            speakers.setdefault(u.speaker, []).append((max(0, u.start/1000-0.2), u.end/1000+0.2))

        st.subheader("🎧 Download Karo")
        for sp, segs in speakers.items():
            parts = []
            for i,(s,e) in enumerate(segs):
                p = os.path.join(tmp, f"{sp}_{i}.wav")
                subprocess.run(["ffmpeg","-y","-i",clean_path,"-ss",str(s),"-to",str(e),"-ar","16000","-ac","1",p], capture_output=True)
                if os.path.exists(p):
                    parts.append(p)
            list_path = os.path.join(tmp, f"{sp}.txt")
            with open(list_path,"w") as lf:
                for p in parts: lf.write(f"file '{p}'\n")
            out_path = os.path.join(tmp, f"{sp}.mp3")
            subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,"-c:a","libmp3lame",out_path], capture_output=True)
            if os.path.exists(out_path):
                with open(out_path,"rb") as f:
                    st.download_button(f"⬇️ {sp} Download", f.read(), file_name=f"{sp}.mp3", key=sp)
