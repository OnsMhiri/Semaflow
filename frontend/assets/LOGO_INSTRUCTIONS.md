# How to Add Your Logo to Semaflow

## Quick Steps

1. **Save your logo** to this directory:
   ```
   /home/chakster/Documents/Internship-Devops/frontend/assets/logo.png
   ```

2. **Recommended logo specifications**:
   - Format: PNG with transparent background (preferred) or JPG
   - Size: 200x200 pixels to 500x500 pixels
   - Aspect ratio: Square (1:1) works best
   - File name: `logo.png` or `logo.svg`

3. **Update the code** in `app.py`:
   
   Find the `render_login()` function and locate this section:
   ```html
   <div class="login-logo">
       🛠️
       <!-- TO USE YOUR LOGO: Uncomment this line and replace with your logo path
       <img src="app/static/logo.png" alt="Semaflow Logo" style="width:70px;height:70px;object-fit:contain;" />
       -->
   </div>
   ```

4. **Replace it with**:
   ```html
   <div class="login-logo">
       <img src="assets/logo.png" alt="Semaflow Logo" style="width:70px;height:70px;object-fit:contain;" />
   </div>
   ```

## Alternative: Using Streamlit's Image Component

If the above doesn't work, you can use Streamlit's built-in image component:

1. Save your logo to `assets/logo.png`

2. In `app.py`, replace the HTML logo section with:
   ```python
   col1, col2, col3 = st.columns([1, 1, 1])
   with col2:
       st.image("assets/logo.png", width=100)
   st.markdown("<h1 style='text-align:center;'>Semaflow</h1>", unsafe_allow_html=True)
   ```

## Logo Placement Locations

Your logo appears in:
- **Login page**: Large centered logo (100x100px container)
- **Sidebar**: Small logo (42x42px container) - currently shows 🛠️ emoji
- **Page icon**: Browser tab icon (favicon)

To update the sidebar logo, search for this in `app.py`:
```html
<div style="width:42px;height:42px;background:linear-gradient(135deg, {PURPLE} 0%, #5B21B6 100%);
```

Replace with your logo image tag.

## Tips

- **Dark mode**: Make sure your logo looks good on both light and dark backgrounds
- **Transparent background**: Use PNG with transparency for best results
- **SVG format**: For scalable logos, use SVG format
- **Test it**: After adding, restart the Streamlit app to see your logo

## Need Help?

If you have issues displaying your logo, make sure:
1. The file path is correct
2. The image file exists in the assets folder
3. The file has read permissions: `chmod 644 assets/logo.png`
4. Restart the Streamlit application after making changes
