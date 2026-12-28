import streamlit as st
import assemblyai as aai
import subprocess, os, tempfile

st.title("6 Logo Ki Awaaz Alag Karo")

api_key = st.text_input("Apni AssemblyAI Key Daalo", type="password")
num_speakers = st.slider("Kitne log hai file me?", 2, 6, 2)
uploaded_file = st.file_uploader("Apni Audio / Video File Chuno", type=["mp3","wav","m4a","ogg","flac","webm","mp4","mov","aac","opus","wma","aiff"])

if uploaded_file and api_key:
    if st.button("Alag Karo"):
        aai.settings.api_key = api_key
        
        with tempfile.TemporaryDirectory() as tmp:
            ext = uploaded_file.name.split(".")[-1]
            in_path = os.path.join(tmp, f"input.{ext}")
            with open(in_path, "wb") as f:
                f.write(uploaded_file.getvalue())

            with st.spinner("Thoda wait karo, alag ho raha hai..."):
                transcriber = aai.Transcriber()
                config = aai.TranscriptionConfig(
                    speaker_labels=True,
                    speakers_expected=num_speakers,
                    language_code="hi"
                )
                transcript = transcriber.transcribe(in_path, config=config)

            if transcript.status == aai.TranscriptStatus.error:
                st.error(f"Error: {transcript.error}")
            else:
                st.success("Ho Gaya!")
                speakers = {}
                for u in transcript.utterances:
                    st.write(f"**{u.speaker}** ({u.start/1000:.1f}s): {u.text}")
                    speakers.setdefault(u.speaker, []).append((u.start/1000, u.end/1000))

                for sp, segs in speakers.items():
                    parts = []
                    for i, (s, e) in enumerate(segs):
                        p = os.path.join(tmp, f"{sp}_{i}.wav")
                        subprocess.run(["ffmpeg","-y","-ss",str(s),"-to",str(e),"-i",in_path,"-ar","16000","-ac","1",p], capture_output=True)
                        parts.append(p)
                    list_path = os.path.join(tmp, f"{sp}.txt")
                    with open(list_path, "w") as lf:
                        for p in parts:
                            lf.write(f"file '{p}'\n")
                    out_path = os.path.join(tmp, f"{sp}.mp3")
                    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,out_path], capture_output=True)
                    with open(out_path, "rb") as f:
                        st.download_button(f"{sp} Ki Audio Download Karo", f.read(), file_name=f"{sp}.mp3", key=sp)
