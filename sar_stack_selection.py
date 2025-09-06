#!/usr/bin/env python3

import asf_search as asf
from datetime import datetime
import zipfile
import xml.etree.ElementTree as ET
from copy import deepcopy
import pickle
from os.path import exists
from os import mkdir

# --- Fonksiyon: KMZ'den WKT'ye çevirme ---
def kmz_to_wkt(kmz_path):
    """
    KMZ dosyasından <coordinates> bilgisini okuyup WKT poligon döndürür.
    """
    with zipfile.ZipFile(kmz_path, 'r') as kmz:
        kml_filename = [n for n in kmz.namelist() if n.endswith('.kml')][0]
        with kmz.open(kml_filename) as kml_file:
            tree = ET.parse(kml_file)
            root = tree.getroot()
            ns = {'kml': 'http://www.opengis.net/kml/2.2'}
            coords = root.find('.//kml:coordinates', ns).text.strip()

            points = []
            for c in coords.split():
                lon, lat, *_ = c.split(',')
                points.append(f"{lon} {lat}")

            if points[0] != points[-1]:
                points.append(points[0])

            return f"POLYGON(({', '.join(points)}))"

# --- Fonksiyon: Stack'i Temizleme ---
def clean_stack(stack_to_clean):
    """
    Bir stack'i None baselines'lardan temizler ve yeni bir kopyasını döndürür.
    """
    cleaned_stack = deepcopy(stack_to_clean)
    frames_to_remove = []
    for scene in cleaned_stack:
        pp_bl = scene.properties.get('perpendicularBaseline')
        tm_pl = scene.properties.get('temporalBaseline')
        if pp_bl is None or tm_pl is None:
            frames_to_remove.append(scene)

    for scene in frames_to_remove:
        cleaned_stack.remove(scene)
    
    return cleaned_stack


def main():
    """
    Ana fonksiyon: Veri işleme akışını yönetir.
    """
    # --- Arama ve İşleme Parametreleri ---
    kmz_dosya_yolu = "areaofinterest.kmz"
    start_date = '2025-01-01'
    end_date = '2025-09-01'

    try:
        polygon = kmz_to_wkt(kmz_dosya_yolu)
        print(f"KMZ dosyasından WKT poligonu başarıyla oluşturuldu.")
        ##print(f"Oluşturulan poligon: {polygon[:60]}...")
    except FileNotFoundError:
        print(f"Hata: Belirtilen KMZ dosyası '{kmz_dosya_yolu}' bulunamadı.")
        polygon = None

    if polygon:
        start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
        end_datetime = datetime.strptime(end_date, '%Y-%m-%d')

        if not exists('./data'):
            mkdir('./data')

        # --- Ascending veriler için işlem ---
        print("\n---")
        print("Ascending yörünge verileri aranıyor...")
        ascending_results = asf.search(
            platform=asf.PLATFORM.SENTINEL1,
            processingLevel=asf.PRODUCT_TYPE.SLC,
            intersectsWith=polygon,
            start=start_datetime,
            end=end_datetime,
            flightDirection=asf.FLIGHT_DIRECTION.ASCENDING
        )

        if ascending_results:
            # İlk sonucu ana sahne olarak al ve stack oluştur
            reference_scene = ascending_results[0]
            ascending_stack = reference_scene.stack()

            if ascending_stack:
                print(f"Ascending yörüngede {len(ascending_stack)} sahnelik bir stack oluşturuldu.")

                # Filtreleme bilgilerini ilk sahneden dinamik olarak al
                frame_num = ascending_stack[0].properties.get('frameNumber')
                rel_orb_num = ascending_stack[0].properties.get('orbitNumber') or ascending_stack[0].properties.get('pathNumber')
                print(f"Ascending için dinamik olarak alınan bilgiler: Frame={frame_num}, Orbit={rel_orb_num}")

                print("\nAscending Stack için temizleme ve filtreleme yapılıyor.")
                cleaned_stack = clean_stack(ascending_stack)

                frames_to_remove = []
                for scene in cleaned_stack:
                    fr = scene.properties.get('frameNumber')
                    rel = scene.properties.get('orbitNumber') or scene.properties.get('pathNumber')
                    if fr != frame_num or rel != rel_orb_num:
                        frames_to_remove.append(scene)
                
                for scene in frames_to_remove:
                    cleaned_stack.remove(scene)
                
                print(f"  - Temizlenen ve filtrelenen stack'te {len(cleaned_stack)} sahne kaldı.")

                if cleaned_stack:
                    dir_path = './data/ascending'
                    if not exists(dir_path):
                        mkdir(dir_path)
                    
                    file_name = f"ascending_{frame_num}_{rel_orb_num}.pkl"
                    file_path = f"{dir_path}/{file_name}"

                    with open(file_path, 'wb') as f:
                        pickle.dump(cleaned_stack, f)
                    print(f"  - Stack, {file_path} adresine kaydedildi.")
            else:
                print("Bulunan ascending sonuçları için stack oluşturulamadı.")
        else:
            print("Belirtilen kriterlerde ascending yörünge verisi bulunamadı.")

        # --- Descending veriler için işlem ---
        print("\n---")
        print("Descending yörünge verileri aranıyor...")
        descending_results = asf.search(
            platform=asf.PLATFORM.SENTINEL1,
            processingLevel=asf.PRODUCT_TYPE.SLC,
            intersectsWith=polygon,
            start=start_datetime,
            end=end_datetime,
            flightDirection=asf.FLIGHT_DIRECTION.DESCENDING
        )

        if descending_results:
            # İlk sonucu ana sahne olarak al ve stack oluştur
            reference_scene = descending_results[0]
            descending_stack = reference_scene.stack()

            if descending_stack:
                print(f"Descending yörüngede {len(descending_stack)} sahnelik bir stack oluşturuldu.")
                
                # Filtreleme bilgilerini ilk sahneden dinamik olarak al
                frame_num = descending_stack[0].properties.get('frameNumber')
                rel_orb_num = descending_stack[0].properties.get('orbitNumber') or descending_stack[0].properties.get('pathNumber')
                print(f"Descending için dinamik olarak alınan bilgiler: Frame={frame_num}, Orbit={rel_orb_num}")

                print("\nDescending Stack için temizleme ve filtreleme yapılıyor.")
                cleaned_stack = clean_stack(descending_stack)
                
                frames_to_remove = []
                for scene in cleaned_stack:
                    fr = scene.properties.get('frameNumber')
                    rel = scene.properties.get('orbitNumber') or scene.properties.get('pathNumber')
                    if fr != frame_num or rel != rel_orb_num:
                        frames_to_remove.append(scene)
                
                for scene in frames_to_remove:
                    cleaned_stack.remove(scene)

                print(f"  - Temizlenen ve filtrelenen stack'te {len(cleaned_stack)} sahne kaldı.")
                
                if cleaned_stack:
                    dir_path = './data/descending'
                    if not exists(dir_path):
                        mkdir(dir_path)

                    file_name = f"descending_{frame_num}_{rel_orb_num}.pkl"
                    file_path = f"{dir_path}/{file_name}"

                    with open(file_path, 'wb') as f:
                        pickle.dump(cleaned_stack, f)
                    print(f"  - Stack, {file_path} adresine kaydedildi.")
            else:
                print("Bulunan descending sonuçları için stack oluşturulamadı.")
        else:
            print("Belirtilen kriterlerde descending yörünge verisi bulunamadı.")


if __name__ == "__main__":
    main()
    