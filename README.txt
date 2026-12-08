AMAZON ASSIST - CUSTOMER SUPPORT CHATBOT

RUN IN VS CODE (WINDOWS)
1. Extract the ZIP file.
2. In VS Code, choose File > Open Folder and open the extracted Amazon_Assist_Improved folder.
3. Open Terminal > New Terminal.
4. Run these commands one by one:

   python -m venv venv
   venv\Scripts\python.exe -m pip install -r requirements.txt
   venv\Scripts\python.exe app.py

5. Open Chrome and visit:
   http://127.0.0.1:5000

If you already have a venv, you can skip the first command.
Keep the terminal open while using the website. Press Ctrl+C to stop the server.

FEATURES
- Step-by-step FAQ guidance for order tracking, returns/replacements, refunds,
  payments, damaged/wrong/missing items, late delivery, cancellation, account help
  and contacting customer service.
- Voice-to-text input (browser support and microphone permission required).
- Optional JPG/JPEG/PNG/WEBP photo attachment (max 5 MB).
- SQLite chat session history.
- Responsive customer support webpage.

IMPORTANT LIMITATIONS
This is an independent customer-support prototype. It is not operated by Amazon
and does not sign in to Amazon, access live orders, issue refunds, cancel orders,
create returns, contact live agents or process payments. The answers provide
general navigation guidance. Exact options and eligibility depend on the order,
product, seller and current Amazon policy. Photo attachments are stored locally
in the uploads folder; the chatbot does not analyse the image.
Never enter passwords, OTPs, UPI PINs, CVVs or full payment details.
