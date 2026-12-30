import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type LanguageCode =
  | "en"
  | "hi"
  | "te"
  | "ta"
  | "or"
  | "kn"
  | "mr"
  | "ml"
  | "bn"
  | "ur"
  | "bho"
  | "kok";

export const SUPPORTED_LANGUAGES: { code: LanguageCode; label: string; native: string }[] = [
  { code: "en", label: "English", native: "English" },
  { code: "hi", label: "Hindi", native: "हिन्दी" },
  { code: "te", label: "Telugu", native: "తెలుగు" },
  { code: "ta", label: "Tamil", native: "தமிழ்" },
  { code: "or", label: "Odia", native: "ଓଡ଼ିଆ" },
  { code: "kn", label: "Kannada", native: "ಕನ್ನಡ" },
  { code: "mr", label: "Marathi", native: "मराठी" },
  { code: "ml", label: "Malayalam", native: "മലയാളം" },
  { code: "bn", label: "Bengali", native: "বাংলা" },
  { code: "ur", label: "Urdu", native: "اردو" },
  { code: "bho", label: "Bhojpuri", native: "भोजपुरी" },
  { code: "kok", label: "Konkani", native: "कोंकणी" },
];

type TranslationKeys = {
  navDiscover: string;
  navPlan: string;
  origin: string;
  destination: string;
  launchTripOs: string;
  browseCities: string;
  closeMatrix: string;
  planYourTrip: string;
  planSubtitle: string;
  stepCities: string;
  stepDates: string;
  stepTravellers: string;
  stepBudget: string;
  stepHotel: string;
  stepPlaces: string;
  stepReview: string;
  back: string;
  continueBtn: string;
  createTrip: string;
  downloadPlan: string;
  aiAutoFill: string;
  addPlace: string;
  travelAssistant: string;
};

const EN: TranslationKeys = {
  navDiscover: "Discover OS",
  navPlan: "Plan & Launch",
  origin: "Origin",
  destination: "Destination",
  launchTripOs: "Launch Trip OS",
  browseCities: "Browse 20 Indian Cities",
  closeMatrix: "Close City Matrix",
  planYourTrip: "Plan Your Trip",
  planSubtitle:
    "Configure your dates, travellers, budget, hotel, and day-wise places to launch deterministic itinerary optimization.",
  stepCities: "Cities",
  stepDates: "Dates",
  stepTravellers: "Travellers",
  stepBudget: "Budget & Mode",
  stepHotel: "Hotel",
  stepPlaces: "Places",
  stepReview: "Review",
  back: "Back",
  continueBtn: "Continue",
  createTrip: "Create Trip",
  downloadPlan: "Download Plan",
  aiAutoFill: "AI Auto-Fill Places",
  addPlace: "+ Add Place",
  travelAssistant: "Travel Assistant",
};

const TRANSLATIONS: Record<LanguageCode, TranslationKeys> = {
  en: EN,
  hi: {
    ...EN,
    navDiscover: "डिस्कवर OS",
    navPlan: "योजना और लॉन्च",
    origin: "प्रस्थान शहर",
    destination: "गंतव्य शहर",
    launchTripOs: "ट्रिप OS शुरू करें",
    browseCities: "20 भारतीय शहर देखें",
    closeMatrix: "शहर सूची बंद करें",
    planYourTrip: "अपनी यात्रा की योजना बनाएं",
    stepCities: "शहर",
    stepDates: "तिथियाँ",
    stepTravellers: "यात्री",
    stepBudget: "बजट और माध्यम",
    stepHotel: "होटल",
    stepPlaces: "स्थान",
    stepReview: "समीक्षा",
    back: "पीछे",
    continueBtn: "आगे बढ़ें",
    createTrip: "यात्रा बनाएं",
    downloadPlan: "योजना डाउनलोड करें",
    aiAutoFill: "AI से स्थान भरें",
    addPlace: "+ स्थान जोड़ें",
    travelAssistant: "यात्रा सहायक",
  },
  te: {
    ...EN,
    navDiscover: "డిస్కవర్ OS",
    navPlan: "ప్లాన్ & లాంచ్",
    origin: "ప్రారంభ నగరం",
    destination: "గమ్యస్థానం",
    launchTripOs: "ట్రిప్ OS ప్రారంభించండి",
    browseCities: "20 భారతీయ నగరాలు",
    planYourTrip: "మీ ప్రయాణాన్ని ప్లాన్ చేయండి",
    stepCities: "నగరాలు",
    stepDates: "తేదీలు",
    stepTravellers: "ప్రయాణికులు",
    stepBudget: "బడ్జెట్",
    stepHotel: "హోటల్",
    stepPlaces: "ప్రదేశాలు",
    stepReview: "సమీక్ష",
    back: "వెనుకకు",
    continueBtn: "కొనసాగండి",
    createTrip: "ట్రిప్ సృష్టించండి",
    downloadPlan: "ప్లాన్ డౌన్‌లోడ్",
    aiAutoFill: "AI ఆటో-ఫిల్",
    addPlace: "+ ప్రదేశం జోడించండి",
    travelAssistant: "ప్రయాణ సహాయకుడు",
  },
  ta: {
    ...EN,
    navDiscover: "டிஸ்கவர் OS",
    navPlan: "திட்டம் & தொடக்கம்",
    origin: "புறப்படும் நகரம்",
    destination: "சேரும் நகரம்",
    launchTripOs: "பயணத்தைத் தொடங்கு",
    browseCities: "20 இந்திய நகரங்கள்",
    planYourTrip: "உங்கள் பயணத்தைத் திட்டமிடுங்கள்",
    stepCities: "நகரங்கள்",
    stepDates: "தேதிகள்",
    stepTravellers: "பயணிகள்",
    stepBudget: "பட்ஜெட்",
    stepHotel: "ஹோட்டல்",
    stepPlaces: "இடங்கள்",
    stepReview: "மதிப்பாய்வு",
    back: "பின்",
    continueBtn: "தொடரவும்",
    createTrip: "பயணத்தை உருவாக்கு",
    downloadPlan: "திட்டத்தைப் பதிவிறக்கு",
    aiAutoFill: "AI தானாக நிரப்பு",
    addPlace: "+ இடம் சேர்",
    travelAssistant: "பயண உதவியாளர்",
  },
  or: {
    ...EN,
    navDiscover: "ଡିସକଭର୍ OS",
    navPlan: "ଯୋଜନା ଓ ଲଞ୍ଚ୍",
    origin: "ଆରମ୍ଭ ସହର",
    destination: "ଗନ୍ତବ୍ୟ ସହର",
    launchTripOs: "ଟ୍ରିପ୍ OS ଆରମ୍ଭ କରନ୍ତୁ",
    planYourTrip: "ଆପଣଙ୍କ ଯାତ୍ରା ଯୋଜନା କରନ୍ତୁ",
    back: "ପଛକୁ",
    continueBtn: "ଆଗକୁ",
    createTrip: "ଯାତ୍ରା ତିଆରି କରନ୍ତୁ",
    downloadPlan: "ଯୋଜନା ଡାଉନଲୋଡ୍",
    aiAutoFill: "AI ଅଟୋ-ଫିଲ୍",
    addPlace: "+ ସ୍ଥାନ ଯୋଡନ୍ତୁ",
  },
  kn: {
    ...EN,
    navDiscover: "ಡಿಸ್ಕವರ್ OS",
    navPlan: "ಪ್ಲಾನ್ & ಲಾಂಚ್",
    origin: "ಮೂಲ ನಗರ",
    destination: "ಗಮ್ಯಸ್ಥಾನ",
    launchTripOs: "ಟ್ರಿಪ್ OS ಪ್ರಾರಂಭಿಸಿ",
    planYourTrip: "ನಿಮ್ಮ ಪ್ರವಾಸವನ್ನು ಯೋಜಿಸಿ",
    back: "ಹಿಂದಕ್ಕೆ",
    continueBtn: "ಮುಂದುವರಿಸಿ",
    createTrip: "ಪ್ರವಾಸ ರಚಿಸಿ",
    downloadPlan: "ಯೋಜನೆ ಡೌನ್‌ಲೋಡ್",
    aiAutoFill: "AI ಆಟೋ-ಫಿಲ್",
    addPlace: "+ ಸ್ಥಳ ಸೇರಿಸಿ",
  },
  mr: {
    ...EN,
    navDiscover: "डिस्कव्हर OS",
    navPlan: "नियोजन आणि लॉन्च",
    origin: "प्रारंभ शहर",
    destination: "गंतव्य शहर",
    launchTripOs: "ट्रिप OS सुरू करा",
    browseCities: "20 भारतीय शहरे पहा",
    planYourTrip: "तुमच्या सहलीचे नियोजन करा",
    stepCities: "शहरे",
    stepDates: "तारखा",
    stepTravellers: "प्रवासी",
    stepBudget: "बजेट आणि माध्यम",
    stepHotel: "हॉटेल",
    stepPlaces: "ठिकाणे",
    stepReview: "आढावा",
    back: "मागे",
    continueBtn: "पुढे जा",
    createTrip: "सहल तयार करा",
    downloadPlan: "नियोजन डाउनलोड करा",
    aiAutoFill: "AI ने ठिकाणे भरा",
    addPlace: "+ ठिकाण जोडा",
    travelAssistant: "प्रवास सहाय्यक",
  },
  ml: {
    ...EN,
    navDiscover: "ഡിസ്കവർ OS",
    navPlan: "പ്ലാൻ & ലോഞ്ച്",
    origin: "പുറപ്പെടുന്ന നഗരം",
    destination: "ലക്ഷ്യസ്ഥാനം",
    launchTripOs: "ട്രിപ്പ് OS തുടങ്ങുക",
    planYourTrip: "നിങ്ങളുടെ യാത്ര പ്ലാൻ ചെയ്യുക",
    back: "പിന്നിലേക്ക്",
    continueBtn: "തുടരുക",
    createTrip: "യാത്ര സൃഷ്ടിക്കുക",
    downloadPlan: "പ്ലാൻ ഡൗൺലോഡ്",
    aiAutoFill: "AI ഓട്ടോ-ഫിൽ",
    addPlace: "+ സ്ഥലം ചേർക്കുക",
  },
  bn: {
    ...EN,
    navDiscover: "ডিসকভার OS",
    navPlan: "প্ল্যান ও লঞ্চ",
    origin: "যাত্রা শুরুর শহর",
    destination: "গন্তব্য শহর",
    launchTripOs: "ট্রিপ OS চালু করুন",
    planYourTrip: "আপনার ভ্রমণ পরিকল্পনা করুন",
    back: "পিছনে",
    continueBtn: "এগিয়ে যান",
    createTrip: "ট্রিপ তৈরি করুন",
    downloadPlan: "প্ল্যান ডাউনলোড",
    aiAutoFill: "AI অটো-ফিল",
    addPlace: "+ স্থান যোগ করুন",
  },
  ur: {
    ...EN,
    navDiscover: "ڈسکور OS",
    navPlan: "منصوبہ اور آغاز",
    origin: "ابتدائی شہر",
    destination: "منزل",
    launchTripOs: "ٹرپ OS شروع کریں",
    planYourTrip: "اپنے سفر کی منصوبہ بندی کریں",
    back: "واپس",
    continueBtn: "جاری رکھیں",
    createTrip: "سفر بنائیں",
    downloadPlan: "منصوبہ ڈاؤن لوڈ کریں",
    aiAutoFill: "AI آٹو فل",
    addPlace: "+ جگہ شامل کریں",
  },
  bho: {
    ...EN,
    navDiscover: "डिस्कवर OS",
    navPlan: "योजना आ लॉन्च",
    origin: "शुरू करे के शहर",
    destination: "जाए के शहर",
    launchTripOs: "ट्रिप OS चालू करीं",
    planYourTrip: "अपना यात्रा के योजना बनाईं",
    back: "पाछे",
    continueBtn: "आगे बढ़ीं",
    createTrip: "यात्रा बनाईं",
    downloadPlan: "योजना डाउनलोड करीं",
    aiAutoFill: "AI से जगह भरीं",
    addPlace: "+ जगह जोड़ीं",
  },
  kok: {
    ...EN,
    navDiscover: "डिस्कव्हर OS",
    navPlan: "येवजण आनी लाँच",
    origin: "सुरुवातेचें शार",
    destination: "गंतव्य शार",
    launchTripOs: "ट्रिप OS सुरू करात",
    planYourTrip: "तुमच्या भोंवडेची येवजण करात",
    back: "फाटीं",
    continueBtn: "फुडें वचात",
    createTrip: "भोंवडी तयार करात",
    downloadPlan: "येवजण डाउनलोड करात",
    aiAutoFill: "AI वरवीं सुवाती भरात",
    addPlace: "+ सुवात जोडात",
  },
};

interface I18nContextValue {
  lang: LanguageCode;
  setLang: (code: LanguageCode) => void;
  t: TranslationKeys;
}

const I18nContext = createContext<I18nContextValue>({
  lang: "en",
  setLang: () => undefined,
  t: EN,
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<LanguageCode>(() => {
    const saved = typeof window !== "undefined" ? window.localStorage.getItem("tg_lang") : null;
    return (saved && saved in TRANSLATIONS ? saved : "en") as LanguageCode;
  });

  const setLang = (code: LanguageCode) => {
    setLangState(code);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("tg_lang", code);
    }
  };

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ur" ? "rtl" : "ltr";
  }, [lang]);

  return (
    <I18nContext.Provider value={{ lang, setLang, t: TRANSLATIONS[lang] ?? EN }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  return useContext(I18nContext);
}
