import streamlit as st

st.markdown("""
<div style="background:lightblue; height:120px; padding:10px; border-radius:10px;">
    <h3>Card Title</h3>
    <p>Card content</p>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<style>
div[data-testid="stVerticalBlock"] > div:has(div.stButton) {
    margin-top: -130px !important;
    position: relative !important;
    z-index: 10 !important;
}
div.stButton > button {
    opacity: 0.5 !important;
    height: 120px !important;
    width: 100% !important;
    background-color: red !important;
}
</style>
""", unsafe_allow_html=True)

if st.button("invisible button"):
    st.write("Clicked!")
