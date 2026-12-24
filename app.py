import streamlit as st
import assemblyai as aai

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
