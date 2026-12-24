import streamlit as st
import assemblyai as aai
from pydub import AudioSegment
import io

st.title("6 Logo Ki Awaaz Alag Karo")

api_key = st.text_input("Apni AssemblyAI Key Daalo", type="password")
uploaded_file = st.file_uploader("Apni Audio File Chuno", type=["mp3", "wav", "m4a"])

if uploaded_file and api_key:
    if st.button("Alag Karo"):
        st.write("Thoda wait karo, alag ho raha hai...")
        aai.settings.api_key = api_key
        transcriber = aai.Transcriber()
        config = aai.TranscriptionConfig(speaker_labels=True, speakers_expected=6)
        transcript = transcriber.transcribe(uploaded_file, config=config)
        st.success("Ho Gaya!")

        audio = AudioSegment.from_file(uploaded_file)
        speakers = {}
        for u in transcript.utterances:
            st.write(f"{u.speaker}: {u.text}")
            clip = audio[u.start:u.end]
            if u.speaker not in speakers:
                speakers[u.speaker] = clip
            else:
                speakers[u.speaker] += clip

        for sp, clip in speakers.items():
            buf = io.BytesIO()
            clip.export(buf, format="mp3")
            st.download_button(f"{sp} Ki Audio Download Karo", buf.getvalue(), file_name=f"{sp}.mp3")
