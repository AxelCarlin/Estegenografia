import os
import math
from PIL import Image
from collections import Counter

def get_entropy(data):
    """Calcula la entropía de Shannon de los datos proporcionados."""
    if not data:
        return 0
    entropy = 0
    counter = Counter(data)
    length = len(data)
    for count in counter.values():
        p_x = count / length
        entropy += - p_x * math.log2(p_x)
    return entropy

def analyze_lsb(image_path):
    """Analiza los bits menos significativos (LSB) en busca de anomalías y extrae texto heurísticamente."""
    img = Image.open(image_path)
    file_size = os.path.getsize(image_path)
    width, height = img.size
    mode = img.mode
    format_type = img.format
    
    img_conv = img.convert("RGB")
    pixels = list(img_conv.getdata())
    
    lsbs = []
    for r, g, b in pixels:
        lsbs.append(r & 1)
        lsbs.append(g & 1)
        lsbs.append(b & 1)
    
    entropy = get_entropy(lsbs)
    
    # Intento heurístico de extraer texto ASCII de los LSB
    # Agrupamos los bits en bytes (8 bits)
    possible_text = ""
    if entropy > 0.5: # Solo intentamos si hay algo de entropía
        all_bits = "".join(map(str, lsbs))
        chunks = [all_bits[i:i+8] for i in range(0, min(len(all_bits), 8000), 8)] # Limitar a los primeros 1000 bytes
        chars = []
        for chunk in chunks:
            if len(chunk) == 8:
                val = int(chunk, 2)
                if 32 <= val <= 126: # Rango ASCII imprimible
                    chars.append(chr(val))
                else:
                    chars.append(".") # Carácter no imprimible
        
        # Filtramos para ver si hay secuencias de texto legibles
        extracted_raw = "".join(chars)
        # Si más del 20% son caracteres imprimibles, podría ser texto
        printable_count = sum(1 for c in chars if c != ".")
        if len(chars) > 0 and (printable_count / len(chars)) > 0.3:
            possible_text = extracted_raw[:200] + "..." if len(extracted_raw) > 200 else extracted_raw
            
    stats = {
        "size_kb": file_size / 1024,
        "dimensions": f"{width}x{height}",
        "mode": mode,
        "format": format_type,
        "possible_text": possible_text
    }
    
    return entropy, stats
def strip_metadata(img):
    """Crea una nueva imagen con solo los datos de píxeles para eliminar metadatos."""
    data = list(img.getdata())
    new_img = Image.new(img.mode, img.size)
    new_img.putdata(data)
    return new_img

def hide_image(cover_path, secret_path, output_path):
    # Cargar imágenes
    cover = Image.open(cover_path).convert("RGB")
    secret = Image.open(secret_path).convert("RGB")
    
    # Asegurar mismo tamaño
    secret = secret.resize(cover.size)
    
    # Obtener píxeles
    cover_pixels = cover.load()
    secret_pixels = secret.load()
    
    for i in range(cover.size[0]):
        for j in range(cover.size[1]):
            r1, g1, b1 = cover_pixels[i, j]
            r2, g2, b2 = secret_pixels[i, j]
            
            # Reemplazar los 4 bits menos significativos
            r = (r1 & 0b11110000) | (r2 >> 4)
            g = (g1 & 0b11110000) | (g2 >> 4)
            b = (b1 & 0b11110000) | (b2 >> 4)
            
            cover_pixels[i, j] = (r, g, b)
    
    # Eliminar metadatos al guardar
    clean_cover = strip_metadata(cover)
    clean_cover.save(output_path, "PNG", optimize=True)
    print(f"Imagen guardada como {output_path} (Metadatos eliminados)")

def extract_image(stego_path, output_path=None):
    stego = Image.open(stego_path).convert("RGB")
    extracted = Image.new("RGB", stego.size)
    pixels = stego.load()
    new_pixels = extracted.load()
    
    for i in range(stego.size[0]):
        for j in range(stego.size[1]):
            r, g, b = pixels[i, j]
            # Extraer los 4 bits ocultos y escalar a 0-255
            r = ((r & 0b00001111) << 4) | 0b1111
            g = ((g & 0b00001111) << 4) | 0b1111
            b = ((b & 0b00001111) << 4) | 0b1111
            new_pixels[i, j] = (r, g, b)
    
    if output_path:
        extracted.save(output_path)
        print(f"Imagen extraída guardada como {output_path}")
    return extracted

def batch_analyze(folder_path, output_folder="results"):
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    report_path = os.path.join(output_folder, "analysis_report.txt")
    
    with open(report_path, "w", encoding="utf-8") as report:
        report.write("======================================================================\n")
        report.write(f"REPORTE INTEGRAL DE ANÁLISIS DE ESTEGANOGRAFÍA\n")
        report.write(f"Directorio analizado: {os.path.abspath(folder_path)}\n")
        report.write(f"Resultados en: {os.path.abspath(output_folder)}\n")
        report.write("======================================================================\n\n")
        
        files = [f for f in os.listdir(folder_path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        
        for filename in files:
            file_path = os.path.join(folder_path, filename)
            entropy, stats = analyze_lsb(file_path)
            
            report.write(f"ARCHIVO: {filename}\n")
            report.write(f"  - Metadatos: {stats['dimensions']} | {stats['format']} | {stats['mode']}\n")
            report.write(f"  - Tamaño: {stats['size_kb']:.2f} KB | Entropía LSB: {entropy:.4f}\n")
            
            # Umbrales
            # 0.9+: Muy sospechoso de datos densos (imagenes/encriptacion)
            # 0.5+: Posible texto o ruido inusual
            
            if entropy > 0.5:
                status = "ALTAMENTE SOSPECHOSO" if entropy > 0.9 else "ANÓMALO"
                report.write(f"  [!] ESTADO: {status}\n")
                
                # 1. Intentar extraccion de TEXTO (siempre por si acaso)
                try:
                    text_extracted = extract_text(file_path)
                    if text_extracted and len(text_extracted.strip()) > 0:
                        report.write(f"  [+] TEXTO ENCONTRADO: {text_extracted}\n")
                        # Guardar texto en archivo individual
                        text_file_name = f"text_{os.path.splitext(filename)[0]}.txt"
                        with open(os.path.join(output_folder, text_file_name), "w", encoding="utf-8") as tf:
                            tf.write(text_extracted)
                        report.write(f"      -> Guardado en: {text_file_name}\n")
                except:
                    pass
                
                # 2. Intentar extraccion de IMAGEN (siempre por si acaso)
                try:
                    img_name = f"image_{os.path.splitext(filename)[0]}.png"
                    img_path = os.path.join(output_folder, img_name)
                    extract_image(file_path, img_path)
                    report.write(f"  [+] IMAGEN EXTRAÍDA: {img_name}\n")
                except:
                    pass
            else:
                report.write("  [.] ESTADO: APARENTEMENTE LIMPIO\n")
            
            report.write("-" * 60 + "\n")
            
    print(f"\n[OK] Análisis finalizado. Reporte: {report_path}")

def hide_text(image_path, text, output_path):
    """Esconde un texto en los bits menos significativos de la imagen."""
    img = Image.open(image_path).convert("RGB")
    pixels = img.load()
    
    # Añadir un marcador de fin (null byte)
    text += "\0"
    binary_text = "".join([format(ord(c), "08b") for c in text])
    data_len = len(binary_text)
    
    idx = 0
    for i in range(img.size[0]):
        for j in range(img.size[1]):
            r, g, b = pixels[i, j]
            
            # Escondemos un bit en cada canal si hay datos
            if idx < data_len:
                r = (r & ~1) | int(binary_text[idx])
                idx += 1
            if idx < data_len:
                g = (g & ~1) | int(binary_text[idx])
                idx += 1
            if idx < data_len:
                b = (b & ~1) | int(binary_text[idx])
                idx += 1
                
            pixels[i, j] = (r, g, b)
            if idx >= data_len:
                break
        if idx >= data_len:
            break
            
    if idx < data_len:
        raise ValueError("El texto es demasiado largo para esta imagen.")
        
    # Guardar sin metadatos
    clean_img = strip_metadata(img)
    clean_img.save(output_path, "PNG", optimize=True)
    print(f"Texto ocultado con éxito en: {output_path}")

def extract_text(image_path):
    """Extrae texto oculto de los LSB de la imagen hasta encontrar un null byte."""
    img = Image.open(image_path).convert("RGB")
    pixels = img.load()
    
    binary_data = ""
    for i in range(img.size[0]):
        for j in range(img.size[1]):
            r, g, b = pixels[i, j]
            binary_data += str(r & 1)
            binary_data += str(g & 1)
            binary_data += str(b & 1)
            
            # Revisar cada 8 bits por el marcador de fin
            if len(binary_data) >= 8 and len(binary_data) % 8 == 0:
                last_bytes = binary_data[-24:] # Revisar ultimos 3 bytes por si el null esta ahi
                for k in range(0, len(last_bytes), 8):
                    if last_bytes[k:k+8] == "00000000":
                        break
                else:
                    continue
                break
        else:
            continue
        break
        
    # Convertir binario a texto
    bytes_list = [binary_data[i:i+8] for i in range(0, len(binary_data), 8)]
    extracted_text = ""
    for b in bytes_list:
        if b == "00000000":
            break
        try:
            char_val = int(b, 2)
            extracted_text += chr(char_val)
        except:
            break
        
    return extracted_text

def menu():
    # Crear carpetas si no existen
    if not os.path.exists("hiddenencript"):
        os.makedirs("hiddenencript")
    if not os.path.exists("results"):
        os.makedirs("results")

    while True:
        print("\n" + "="*45)
        print("      ESTEGANOGRAFÍA PRO - WORKFLOW")
        print("="*45)
        print(" 1. Ocultar IMAGEN (Salida: hiddenencript/)")
        print(" 2. Extraer IMAGEN (Individual)")
        print(" 3. Ocultar TEXTO  (Salida: hiddenencript/)")
        print(" 4. Extraer TEXTO  (Individual)")
        print(" 5. ANALIZAR CARPETA (Reporte: results/)")
        print(" 6. Salir")
        print("="*45)
        
        opcion = input("Selecciona una opción (1-6): ")
        
        if opcion == "1":
            cover = input("Imagen portadora: ")
            secret = input("Imagen secreta: ")
            name = input("Nombre de salida (sin ruta, ej: mi_secreto.png): ")
            if not name.lower().endswith(".png"): name += ".png"
            output = os.path.join("hiddenencript", name)
            try:
                hide_image(cover, secret, output)
            except Exception as e:
                print(f"Error: {e}")
                
        elif opcion == "2":
            stego = input("Imagen con el secreto: ")
            output = input("Nombre de la imagen extraída: ")
            try:
                extract_image(stego, output)
            except Exception as e:
                print(f"Error: {e}")

        elif opcion == "3":
            image_path = input("Imagen original: ")
            text = input("Texto a ocultar: ")
            name = input("Nombre de salida (sin ruta, ej: texto_oculto.png): ")
            if not name.lower().endswith(".png"): name += ".png"
            output = os.path.join("hiddenencript", name)
            try:
                hide_text(image_path, text, output)
            except Exception as e:
                print(f"Error: {e}")

        elif opcion == "4":
            image_path = input("Imagen con texto: ")
            try:
                text = extract_text(image_path)
                print(f"\n[+] TEXTO ENCONTRADO: {text if text else '(No se detectó texto legible)'}")
            except Exception as e:
                print(f"Error: {e}")
                
        elif opcion == "5":
            print("\nCarpetas sugeridas: 'test-images' o 'hiddenencript'")
            dir_path = input("Ruta de la carpeta a analizar: ")
            try:
                batch_analyze(dir_path, "results")
            except Exception as e:
                print(f"Error en análisis: {e}")
                
        elif opcion == "6":
            print("¡Hasta pronto!")
            break
        else:
            print("Opción inválida.")

if __name__ == "__main__":
    menu()