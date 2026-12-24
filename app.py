import streamlit as st
import assemblyai as aai
from pydub import AudioSegment
import io

st.title("2 Logo Ki Awaaz Alag Karo")

api_key = st.text_input("Apni AssemblyAI Key Daalo", type="password")
uploaded_file = st.file_uploader("Apni Audio File Chuno", type=["mp3", "wav", "m4a"])

if uploaded_file and api_key:
    if st.button("Alag Karo"):
        st.write("Thoda wait karo, alag ho raha hai...")
        aai.settings.api_key = api_key
        transcriber = aai.Transcriber()
        config = aai.TranscriptionConfig(speaker_labels=True)
        transcript = transcriber.transcribe(uploaded_file, config=config)
        st.success("Ho Gaya!")

        for u in transcript.utterances:
            st.write(f"{u.speaker}: {u.text}")

        st.write("---")
        st.write("Alag-Alag Audio Download Karo:")

        uploaded_file.seek(0)
        audio = AudioSegment.from_file(uploaded_file)

        speaker_a = AudioSegment.empty()
        speaker_b = AudioSegment.empty()

        for u in transcript.utterances:
            tukda = audio[u.start:u.end]
            if u.speaker == "A":
                speaker_a += tukda
            else:
                speaker_b += tukda

        buf_a = io.BytesIO()
        speaker_a.export(buf_a, format="mp3")
        st.download_button("Speaker A ka Audio Download Karo", buf_a.getvalue(), "Speaker_A.mp3")

        buf_b = io.BytesIO()
        speaker_b.export(buf_b, format="mp3")
        st.download_button("Speaker B ka Audio Download Karo", buf_b.getvalue(), "Speaker_B.mp3")
