# BharatAI Pro — आवश्यक फ़ाइलें व तुरंत सेटअप गाइड (Windows 10 + Pi 5)

यह पैक आपके `D:\BharatAI_Projects\vijaykumarsaksena\` फ़ोल्डर के लिए तैयार किया गया है और **Code-on-GitHub, Data-Offline** नियम का पूरा पालन करता है।

## इस पैक में शामिल फ़ाइलें
1. **`.gitignore`** — `.db`, `.env`, `.key`, `.enc`, `.backup_pass` को Git से बाहर रखता है।
2. **`Check_Safe_Push.bat`** — Windows पर `git push` से पहले संवेदनशील और >25 MB फ़ाइलों की सुरक्षा जाँच।
3. **`hooks/pre-commit`** + **`Install_Git_Guard.bat`** — लोकल Git कमिट सुरक्षा हुक।
4. **`viewer_app.py`** + **`Start_Viewer.bat`** + **`requirements.txt`** — `127.0.0.1:5000` पर चलने वाला हल्का ऑफलाइन Flask व्यूअर, Local RAG और Human-in-the-Loop (HITL) अनुमोदन डैशबोर्ड।
5. **`Modelfile`** व **`Modelfile.fast`** — `qwen2.5:1.5b` के लिए फाइनल v2.1 मॉडल कॉन्फ़िगरेशन।
6. **`eval/golden_eval_20.json`** व **`eval/run_offline_eval.py`** — 20 सवालों का ऑफलाइन Eval और `rag_trace.db` ट्रैकर।
7. **`scripts/pi5_backup_usb.sh`** व **`scripts/pi5_backup_go_nogo.sh`** — Raspberry Pi 5 के लिए AES-256 (PBKDF2 100,000 iterations) USB बैकअप और सत्यापन।

## Windows 10 पर चलाने के 4 आसान चरण
1. इस ZIP को निकालकर सारी फ़ाइलें `D:\BharatAI_Projects\vijaykumarsaksena\` में कॉपी करें।
2. सुरक्षा हुक लगाने के लिए **`Install_Git_Guard.bat`** पर डबल-क्लिक करें।
3. लोकल AI इंटरफ़ेस चलाने के लिए **`Start_Viewer.bat`** पर डबल-क्लिक करें (ब्राउज़र में `http://127.0.0.1:5000` खुल जाएगा)।
   *(नोट: आपका लोकल SQLite डेटाबेस अपने-आप Git फ़ोल्डर से बाहर `D:\BharatAI_Projects\bharatai_data\` में बनेगा।)*
4. GitHub पर कोड भेजने से पहले हमेशा **`Check_Safe_Push.bat`** चलाएँ।

## ऑफलाइन Eval और Modelfile कमांड (जब Ollama चालू हो)
```bash
ollama create bharatai-pro -f Modelfile
python eval/run_offline_eval.py --model qwen2.5:1.5b --prompt-version Modelfile_v2.1
```
