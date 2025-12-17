#!/usr/bin/env python3
"""
Chatbot de Registro con IA - Versión Mejorada
Incluye validaciones y manejo de errores robusto
"""

import re
import requests
from database import Database
from config import OPENROUTER_API_KEY, OPENROUTER_URL, MODEL, HEADERS


class ChatbotRegistro:
    """Chatbot inteligente para registro de pedidos con validaciones"""
    
    def __init__(self):
        self.db = Database()
        self.conversation = []
        self.user_data = {
            'customer_name': None,
            'phone': None,
            'dish_name': None,
            'comments': None
        }
        self.attempts = {'name': 0, 'phone': 0, 'dish': 0}
        self.max_attempts = 3
        
    def validate_name(self, name):
        """Validar que el nombre sea válido"""
        if not name or len(name) < 2:
            return False
        # Solo letras y espacios
        if not re.match(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑ\s]+$', name):
            return False
        # No debe ser una palabra común que no sea nombre
        invalid_words = ['hola', 'si', 'no', 'ok', 'bien', 'gracias', 'quiero']
        if name.lower() in invalid_words:
            return False
        return True
    
    def validate_phone(self, phone):
        """Validar que el teléfono sea válido"""
        if not phone:
            return False
        # Limpiar el teléfono
        clean_phone = re.sub(r'[^\d]', '', phone)
        # Debe tener entre 7 y 12 dígitos
        if len(clean_phone) < 7 or len(clean_phone) > 12:
            return False
        # No debe ser números obvios
        invalid_phones = ['1234567', '12345678', '123456789', '1234567890']
        if clean_phone in invalid_phones:
            return False
        return True
    
    def validate_dish(self, dish):
        """Validar que el platillo sea válido"""
        if not dish or len(dish) < 3:
            return False
        # No debe ser una respuesta genérica
        invalid_responses = ['si', 'no', 'ok', 'bien', 'nada', 'cualquiera']
        if dish.lower() in invalid_responses:
            return False
        return True
    
    def send_to_ai(self, user_message, context=""):
        """Enviar mensaje a OpenRouter con manejo de errores"""
        if not OPENROUTER_API_KEY:
            return "❌ Error: API key no configurada."
        
        system_prompt = f"""Eres un chatbot amigable de un restaurante mexicano llamado "El Buen Sabor". 

Tu trabajo es recopilar información para pedidos de manera conversacional:

DATOS NECESARIOS:
1. NOMBRE del cliente (nombre real, no apodos)
2. TELÉFONO de contacto (número válido)
3. PLATILLO que desea ordenar (comida específica)
4. COMENTARIOS especiales (opcional)

REGLAS:
- Sé amigable pero insiste en datos correctos
- Haz UNA pregunta a la vez
- Usa emojis ocasionalmente
- Si el usuario da datos incompletos, pide que los complete

DATOS ACTUALES:
- Nombre: {self.user_data['customer_name'] or 'Pendiente'}
- Teléfono: {self.user_data['phone'] or 'Pendiente'}  
- Platillo: {self.user_data['dish_name'] or 'Pendiente'}

{context}"""

        messages = [
            {"role": "system", "content": system_prompt},
            *self.conversation[-6:],
            {"role": "user", "content": user_message}
        ]
        
        payload = {
            "model": MODEL,
            "messages": messages,
            "max_tokens": 150,
            "temperature": 0.7
        }
        
        try:
            response = requests.post(OPENROUTER_URL, headers=HEADERS, 
                                   json=payload, timeout=10)
            
            if response.status_code == 200:
                ai_response = response.json()['choices'][0]['message']['content']
                self.conversation.append({"role": "user", "content": user_message})
                self.conversation.append({"role": "assistant", "content": ai_response})
                return ai_response
            
            if response.status_code == 429:
                return "⏳ El servicio está ocupado. Intenta de nuevo."
            
            return f"❌ Error del servicio de IA. Código: {response.status_code}"
                
        except requests.exceptions.Timeout:
            return "⏳ La conexión está lenta. Intenta de nuevo."
        except requests.exceptions.RequestException as e:
            return f"❌ Error de conexión: {str(e)[:50]}..."
        except Exception as e:
            return f"❌ Error inesperado: {str(e)[:50]}..."
    
    def extract_info_from_message(self, message):
        """Extraer y validar información del mensaje"""
        message_lower = message.lower()
        extracted = False
        
        # Extraer nombre - patrones más amplios
        if not self.user_data['customer_name']:
            patterns = ["me llamo", "soy", "mi nombre es", "nombre es", "llamo", "mi nombre:", "soy "]
            
            # Primero intentar con patrones específicos
            for pattern in patterns:
                if pattern in message_lower:
                    parts = message_lower.split(pattern)
                    if len(parts) > 1:
                        potential_name = parts[1].strip().split(',')[0].split(' y ')[0].split(' mi ')[0]
                        name_words = potential_name.split()[:3]
                        potential_name = ' '.join(name_words).title()
                        
                        if self.validate_name(potential_name):
                            self.user_data['customer_name'] = potential_name
                            extracted = True
                            break
            
            # Si no encontró con patrones, buscar nombres comunes al inicio
            if not self.user_data['customer_name']:
                words = message.split()
                if len(words) >= 2:
                    # Buscar combinaciones de 2-3 palabras que podrían ser nombres
                    for i in range(len(words) - 1):
                        potential_name = ' '.join(words[i:i+2]).title()
                        if self.validate_name(potential_name) and len(potential_name) > 4:
                            self.user_data['customer_name'] = potential_name
                            extracted = True
                            break
        
        # Extraer teléfono
        if not self.user_data['phone']:
            # Buscar patrones de teléfono más amplios
            phone_patterns = [
                r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',  # 555-123-4567
                r'\b\d{4}[-.\s]?\d{4}\b',              # 5555-1234
                r'\b\d{10,12}\b',                      # 5551234567
                r'\b\d{8,9}\b'                         # 55512345
            ]
            
            for pattern in phone_patterns:
                phone_match = re.search(pattern, message)
                if phone_match:
                    potential_phone = phone_match.group()
                    if self.validate_phone(potential_phone):
                        self.user_data['phone'] = potential_phone
                        extracted = True
                        break
        
        # Extraer platillo
        if not self.user_data['dish_name']:
            food_keywords = [
                'tacos', 'quesadilla', 'burrito', 'enchilada', 'torta', 'pizza', 
                'hamburguesa', 'pollo', 'carne', 'pescado', 'pasta', 'ensalada'
            ]
            
            dish_patterns = ["quiero", "me gusta", "voy a pedir", "pido"]
            
            for pattern in dish_patterns:
                if pattern in message_lower:
                    parts = message_lower.split(pattern)
                    if len(parts) > 1:
                        potential_dish = parts[1].strip().split(',')[0]
                        if self.validate_dish(potential_dish):
                            self.user_data['dish_name'] = potential_dish.title()
                            extracted = True
                            break
            
            if not self.user_data['dish_name']:
                for food in food_keywords:
                    if food in message_lower:
                        self.user_data['dish_name'] = food.title()
                        extracted = True
                        break
        
        return extracted
    
    def is_complete(self):
        """Verificar si tenemos todos los datos necesarios"""
        return all([
            self.user_data['customer_name'],
            self.user_data['phone'],
            self.user_data['dish_name']
        ])
    
    def show_menu_suggestions(self):
        """Mostrar sugerencias de platillos"""
        print("\n" + "🍽️"*15)
        print("🍽️ NUESTROS PLATILLOS MÁS POPULARES")
        print("🍽️"*15)
        suggestions = [
            "🌮 Tacos al pastor", "🧀 Quesadillas", "🌯 Burritos", 
            "🫔 Enchiladas", "🍕 Pizza", "🍔 Hamburguesas", 
            "🍗 Pollo a la plancha", "🥩 Carne asada",
            "🐟 Pescado empanizado", "🍝 Pasta", "🥗 Ensalada César"
        ]
        for i, dish in enumerate(suggestions, 1):
            print(f"   {i:2d}. {dish}")
        print("\n   ⭐ ¡O cualquier otro platillo que se te antoje!")
        print("-"*45)
    
    def run(self):
        """Ejecutar chatbot"""
        print("\n" + "🌮"*20)
        print("🌮 ¡BIENVENIDO A EL BUEN SABOR! 🌮")
        print("🌮"*20)
        print("🤖 ¡Hola! Soy tu asistente virtual")
        print("😊 Estoy aquí para ayudarte a hacer tu pedido")
        print("💬 Puedes hablarme de forma natural")
        print("📝 Solo necesito algunos datos básicos")
        print("-"*50)
        
        # Mensaje inicial
        response = self.send_to_ai("Hola", 
                                 "El usuario acaba de llegar. Salúdalo de forma muy amigable y pregunta su nombre de manera natural.")
        print(f"\n🤖 {response}")
        
        try:
            interaction_count = 0
            max_interactions = 15
            
            while not self.is_complete() and interaction_count < max_interactions:
                user_input = input("\n👤 ").strip()
                interaction_count += 1
                
                if not user_input:
                    print("🤖 ¡Hola! ¿Sigues ahí? Escribe algo para continuar 😊")
                    continue
                    
                if user_input.lower() in ['salir', 'exit', 'quit', 'cancelar', 'adiós', 'bye']:
                    print("\n👋 ¡Qué lástima que te vayas!")
                    print("🌮 ¡Esperamos verte pronto en El Buen Sabor!")
                    return
                
                # Extraer información
                extracted = self.extract_info_from_message(user_input)
                
                # Mostrar progreso si se extrajo algo
                if extracted:
                    completed = []
                    if self.user_data['customer_name']:
                        completed.append(f"✅ Nombre: {self.user_data['customer_name']}")
                    if self.user_data['phone']:
                        completed.append(f"✅ Teléfono: {self.user_data['phone']}")
                    if self.user_data['dish_name']:
                        completed.append(f"✅ Platillo: {self.user_data['dish_name']}")
                    
                    if completed:
                        print("\n📝 Información recopilada:")
                        for item in completed:
                            print(f"   {item}")
                
                # Generar contexto
                missing = []
                if not self.user_data['customer_name']:
                    missing.append("nombre")
                if not self.user_data['phone']:
                    missing.append("teléfono")
                if not self.user_data['dish_name']:
                    missing.append("platillo")
                
                context_info = []
                if extracted:
                    context_info.append("El usuario proporcionó información.")
                if missing:
                    context_info.append(f"Falta: {', '.join(missing)}")
                
                context = " ".join(context_info)
                
                # Obtener respuesta de IA
                response = self.send_to_ai(user_input, context)
                print(f"🤖 {response}")
            
            # Si no se completó, modo manual inteligente
            if interaction_count >= max_interactions:
                print("\n" + "="*50)
                print("🤖 ¡Perfecto! Vamos a completar tu información")
                print("📝 Solo necesito los datos que faltan")
                print("="*50)
                
                # Solo preguntar lo que falta
                missing_data = []
                if not self.user_data['customer_name']:
                    missing_data.append('nombre')
                if not self.user_data['phone']:
                    missing_data.append('teléfono')
                if not self.user_data['dish_name']:
                    missing_data.append('platillo')
                
                if missing_data:
                    print(f"🔍 Me falta: {', '.join(missing_data)}")
                
                if not self.user_data['customer_name']:
                    print("\n👋 Necesito saber tu nombre")
                    while not self.user_data['customer_name']:
                        name = input("🙋‍♂️ ¿Cómo te llamas? ").strip()
                        if self.validate_name(name):
                            self.user_data['customer_name'] = name.title()
                            print(f"✅ ¡Mucho gusto, {self.user_data['customer_name']}!")
                        else:
                            print("❌ Por favor, escribe tu nombre completo (solo letras)")
                
                if not self.user_data['phone']:
                    name_part = f", {self.user_data['customer_name']}" if self.user_data['customer_name'] else ""
                    print(f"\n📞 Ahora necesito tu teléfono{name_part}")
                    while not self.user_data['phone']:
                        phone = input("📱 ¿Cuál es tu número? ").strip()
                        if self.validate_phone(phone):
                            self.user_data['phone'] = phone
                            print("✅ ¡Perfecto! Ya tengo tu teléfono")
                        else:
                            print("❌ Necesito un número válido (7-12 dígitos)")
                
                if not self.user_data['dish_name']:
                    print(f"\n🍽️ ¡Excelente! Ahora dime qué quieres comer")
                    self.show_menu_suggestions()
                    while not self.user_data['dish_name']:
                        dish = input("\n🤤 ¿Qué se te antoja? ").strip()
                        if self.validate_dish(dish):
                            self.user_data['dish_name'] = dish.title()
                            print(f"✅ ¡{self.user_data['dish_name']} es una excelente elección! 😋")
                        else:
                            print("❌ Dime qué platillo específico quieres")
            
            # Comentarios
            print(f"\n💬 Una última cosa, {self.user_data['customer_name']}...")
            print("¿Tienes alguna preferencia especial?")
            print("💡 Por ejemplo: 'Sin cebolla', 'Extra queso', 'Bien cocido'")
            self.user_data['comments'] = input("📝 Comentarios (o ENTER si no hay): ").strip()
            if not self.user_data['comments']:
                self.user_data['comments'] = "Sin comentarios especiales"
                print("✅ ¡Entendido! Sin comentarios especiales")
            
            # Resumen y confirmación con opción de editar
            while True:
                print("\n" + "="*50)
                print("📋 RESUMEN DE TU PEDIDO")
                print("="*50)
                print(f"   1️⃣ Nombre: {self.user_data['customer_name']}")
                print(f"   2️⃣ Teléfono: {self.user_data['phone']}")
                print(f"   3️⃣ Platillo: {self.user_data['dish_name']}")
                print(f"   4️⃣ Comentarios: {self.user_data['comments']}")
                print("="*50)
                
                print("\n🤔 ¿Todo está correcto?")
                print("┌─────────────────────────────────────────┐")
                print("│  ✅ Escribe 'si' para CONFIRMAR        │")
                print("│  ✏️  Escribe '1' para cambiar NOMBRE    │")
                print("│  ✏️  Escribe '2' para cambiar TELÉFONO  │") 
                print("│  ✏️  Escribe '3' para cambiar PLATILLO  │")
                print("│  ✏️  Escribe '4' para cambiar COMENTARIOS│")
                print("│  ❌ Escribe 'no' para CANCELAR         │")
                print("└─────────────────────────────────────────┘")
                
                choice = input("\n👉 ¿Qué quieres hacer? ").lower().strip()
                
                if choice in ['s', 'si', 'sí', 'yes', 'y', 'confirmar']:
                    # Confirmar pedido
                    print("\n⏳ Procesando tu pedido...")
                    order_id = self.db.save_order(
                        self.user_data['customer_name'],
                        self.user_data['phone'],
                        self.user_data['dish_name'],
                        self.user_data['comments']
                    )
                    
                    if order_id:
                        print("\n" + "🎉"*20)
                        print("🎉 ¡PEDIDO CONFIRMADO! 🎉")
                        print("🎉"*20)
                        print(f"\n📋 Número de pedido: #{order_id}")
                        print(f"👤 Cliente: {self.user_data['customer_name']}")
                        print(f"🍽️ Platillo: {self.user_data['dish_name']}")
                        print("\n🕐 Tiempo estimado: 15-20 minutos")
                        print("📞 Te llamaremos cuando esté listo")
                        print("\n🌮 ¡Gracias por elegir El Buen Sabor!")
                        print("💖 ¡Esperamos que disfrutes tu comida!")
                    else:
                        print("\n❌ Ups! Hubo un problema al guardar tu pedido.")
                        print("🔄 Por favor, intenta de nuevo.")
                    break
                    
                elif choice == '1':
                    # Cambiar nombre
                    print(f"\n👤 Tu nombre actual es: {self.user_data['customer_name']}")
                    print("✏️ Vamos a cambiarlo...")
                    while True:
                        new_name = input("\n🙋‍♂️ Escribe tu nombre completo: ").strip()
                        if self.validate_name(new_name):
                            self.user_data['customer_name'] = new_name.title()
                            print(f"\n✅ ¡Perfecto! Ahora tu nombre es: {self.user_data['customer_name']}")
                            input("👉 Presiona ENTER para continuar...")
                            break
                        else:
                            print("❌ Hmm, ese no parece un nombre válido.")
                            print("💡 Tip: Usa solo letras, como 'Juan Pérez'")
                            
                elif choice == '2':
                    # Cambiar teléfono
                    print(f"\n📞 Tu teléfono actual es: {self.user_data['phone']}")
                    print("✏️ Vamos a cambiarlo...")
                    while True:
                        new_phone = input("\n📱 Escribe tu número de teléfono: ").strip()
                        if self.validate_phone(new_phone):
                            self.user_data['phone'] = new_phone
                            print(f"\n✅ ¡Genial! Tu teléfono es: {self.user_data['phone']}")
                            input("👉 Presiona ENTER para continuar...")
                            break
                        else:
                            print("❌ Ese número no se ve bien.")
                            print("💡 Tip: Usa entre 7 y 12 dígitos, como '555-1234' o '5551234567'")
                            
                elif choice == '3':
                    # Cambiar platillo
                    print(f"\n🍽️ Habías elegido: {self.user_data['dish_name']}")
                    print("✏️ ¡Perfecto! Veamos otras opciones...")
                    self.show_menu_suggestions()
                    
                    while True:
                        new_dish = input("\n🤤 ¿Qué se te antoja ahora? ").strip()
                        if self.validate_dish(new_dish):
                            self.user_data['dish_name'] = new_dish.title()
                            print(f"\n✅ ¡Excelente elección! {self.user_data['dish_name']} suena delicioso 😋")
                            input("👉 Presiona ENTER para continuar...")
                            break
                        else:
                            print("❌ Mmm, necesito saber qué platillo específico quieres.")
                            print("💡 Tip: Dime algo como 'Tacos al pastor' o 'Pizza hawaiana'")
                            
                elif choice == '4':
                    # Cambiar comentarios
                    print(f"\n💬 Tus comentarios actuales: {self.user_data['comments']}")
                    print("✏️ ¿Quieres agregar algo especial?")
                    print("💡 Por ejemplo: 'Sin cebolla', 'Extra queso', 'Bien cocido'")
                    new_comments = input("\n📝 Escribe tus comentarios (o ENTER si no hay): ").strip()
                    if new_comments:
                        self.user_data['comments'] = new_comments
                        print(f"\n✅ ¡Perfecto! Comentarios: {self.user_data['comments']}")
                    else:
                        self.user_data['comments'] = "Sin comentarios especiales"
                        print("\n✅ ¡Entendido! Sin comentarios especiales")
                    input("👉 Presiona ENTER para continuar...")
                    
                elif choice in ['n', 'no', 'cancelar', 'cancel']:
                    print("\n😔 ¡Qué lástima! Tu pedido ha sido cancelado.")
                    print("👋 ¡Esperamos verte pronto en El Buen Sabor!")
                    break
                    
                else:
                    print("\n❌ No entendí esa opción.")
                    print("💡 Escribe 'si' para confirmar, un número (1-4) para editar, o 'no' para cancelar.")
                
        except KeyboardInterrupt:
            print("\n\n👋 ¡Hasta luego!")
        except Exception as e:
            print(f"\n❌ Error inesperado: {e}")


if __name__ == "__main__":
    chatbot = ChatbotRegistro()
    chatbot.run()