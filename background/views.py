from django.http import JsonResponse, HttpResponseNotAllowed
from django.views.decorators.csrf import csrf_exempt
import json
import os
import asyncio
import base64
from Modules.Executioner.weather import Weather
from Modules.Executioner.discord import DiscordAgent
from Modules.Central.cortex import cortex
import json as _json

@csrf_exempt
def health(request):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse({
        'status': 'ok',
        'gemini': cortex.available(),
        'language_center': cortex.available(),
    })

@csrf_exempt
def command(request):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({'error': 'invalid_json'}, status=400)

    command = data.get('command')
    payload = data.get('payload', {})
    platform = data.get('platform')
    user_id = data.get('user_id')

    if not command:
        return JsonResponse({'error': 'command_required'}, status=400)

    lang = payload.get('lang', 'en')

    try:
        if command in ['weather','clima']:
            weather = asyncio.run(Weather().get())
            explanation = cortex.weather_explanation(weather) if cortex.available() else str(weather)
            return JsonResponse({'ok': True, 'type': 'weather', 'data': weather, 'response': str(explanation)})

        if command == 'simple_response':
            context = payload.get('context')
            if not context:
                return JsonResponse({'error': 'context_required'}, status=400)
            response = cortex.simple_response(lang, context) if cortex.available() else 'Language model offline.'
            return JsonResponse({'ok': True, 'response': str(response)})

        if command == 'dialogue':
            # Unified reasoning path: produce main response and optional interaction plan
            context = payload.get('context')
            history = payload.get('history', [])
            if not context:
                return JsonResponse({'error': 'context_required'}, status=400)
            main = cortex.simple_response(lang, context) if cortex.available() else 'Language model offline.'
            # Build a prompt asking for a JSON-encoded followup plan (safe types only)
            plan_prompt = f"""
            You are Providentia's interaction planner. Based on the user's message and system response, produce a concise JSON plan of optional follow-up actions to enrich the conversation. Only use these types:
            - text: send a short one-line follow-up message, field 'content'
            - none: return an empty list if no action is necessary
            Return JSON like: {{"followups":[{{"type":"text","content":"..."}}]}}
            CONTEXT: {context}
            HISTORY: {history}
            SYSTEM_RESPONSE: {main}
            """
            followups = []
            if cortex.available():
                raw = cortex.from_prompt(plan_prompt)
                try:
                    obj = _json.loads(raw)
                    if isinstance(obj, dict) and isinstance(obj.get('followups', []), list):
                        # sanitize limited fields
                        for it in obj['followups']:
                            t = str(it.get('type',''))
                            if t == 'text' and 'content' in it:
                                followups.append({'type':'text','content':str(it['content'])[:500]})
                            elif t == 'react' and 'emoji' in it:
                                followups.append({'type':'react','emoji':str(it['emoji'])[:16]})
                except Exception:
                    followups = []
            return JsonResponse({'ok': True, 'response': str(main), 'followups': followups})

        if command == 'prompt':
            prompt_text = payload.get('prompt')
            if not prompt_text:
                return JsonResponse({'error': 'prompt_required'}, status=400)
            response = cortex.from_prompt(prompt_text) if cortex.available() else 'Language model offline.'
            return JsonResponse({'ok': True, 'response': str(response)})

        if command == 'math':
            op = payload.get('op')
            if not op:
                return JsonResponse({'error': 'op_required'}, status=400)
            result = cortex.math_op(op, payload)
            # If an image was generated, embed base64 for remote clients
            if result.get('ok') and result.get('image_path'):
                try:
                    with open(result['image_path'], 'rb') as f:
                        encoded = base64.b64encode(f.read()).decode('ascii')
                    result['image_b64'] = encoded
                except Exception as e:
                    result['image_error'] = str(e)
            return JsonResponse(result, status=200 if result.get('ok') else 400)

        if command == 'send_discord':
            chat_id = payload.get('chat_id')
            message_text = payload.get('text')
            if not chat_id or not message_text:
                return JsonResponse({'error': 'chat_id_and_text_required'}, status=400)
            async def _send():
                agent = DiscordAgent(gemini_client=None)
                await agent.send_message(message_text, chat_id)
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(_send())
                else:
                    asyncio.run(_send())
            except RuntimeError:
                asyncio.run(_send())
            return JsonResponse({'ok': True, 'queued': True})

        return JsonResponse({'error': 'unknown_command', 'command': command}, status=400)
    except Exception as e:
        return JsonResponse({'error': 'internal_error', 'detail': str(e)}, status=500)
