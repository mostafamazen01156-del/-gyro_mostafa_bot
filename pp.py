import base64
import json
import re
import httpx
token=' توكنك بالبرنامج'
url = "https://search5-noneu.truecaller.com/v2/search"
phone_number = input('The phone  : ')

params = {
    'q': phone_number,
    'countryCode': "IQ",
    'type': "4",
    'encoding': "json"
}
headers = {
    'Host': "search5-noneu.truecaller.com",
    'User-Agent': "Truecaller/26.30.5 (Android;15)",
    'Accept': "application/x-protobuf",
    'Accept-Encoding': "gzip",
    'Authorization': f"Bearer {token}"
}
def parse_truecaller_response(content_bytes):
    raw_str = content_bytes.decode('utf-8', errors='ignore')
    arabic_matches = re.findall(r'[\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+)*', raw_str)
    unique_arabic = list(dict.fromkeys([name.strip() for name in arabic_matches if len(name.strip()) > 1]))
    b64_matches = re.findall(r'eyAi[A-Za-z0-9+/=]+', raw_str)
    decoded_names = []
    
    for match in set(b64_matches):
        try:   
            padded_b64 = match + '=' * (-len(match) % 4)
            decoded_json = json.loads(base64.b64decode(padded_b64).decode('utf-8'))
            if '2' in decoded_json:
                decoded_names.append(decoded_json['2'])
        except Exception:
            pass
    carrier = "غير محدد"
    if "Asiacell" in raw_str:
        carrier = "Asiacell"
    elif "Zain" in raw_str:
        carrier = "Zain"
    elif "Korek" in raw_str:
        carrier = "Korek"
    main_name = unique_arabic[0] if unique_arabic else "غير معروف"
    alt_names = list(set(unique_arabic[1:] + decoded_names))

    return {
        "main_name": main_name,
        "carrier": carrier,
        "alternate_names": alt_names
    }
try:
    with httpx.Client(http2=True, verify=True) as client:
        response = client.get(url, params=params, headers=headers)
        
        if response.status_code == 200:
            result = parse_truecaller_response(response.content)                                    
            print(f" الرقم المطلوب    : +964{phone_number}")
            print(f"الاسم الرئيسي    : {result['main_name']}")
 
            print(" الأسماء البديلة والمقترحة:")
            for idx, name in enumerate(result['alternate_names'], 1):
                print(f"   {idx}. {name}")
        else:
            print(f"{response.status_code}")
            print(response.text)

except Exception as e:
    print(e)
