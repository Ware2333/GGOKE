import random
import base64
from io import BytesIO
from flask import current_app
import redis
from PIL import Image, ImageDraw, ImageFont

def get_redis_client():
    """获取Redis连接"""
    return redis.Redis(
        host=current_app.config['REDIS_CONFIG']['host'],
        port=current_app.config['REDIS_CONFIG']['port'],
        password=current_app.config['REDIS_CONFIG']['password'],
        db=current_app.config['REDIS_CONFIG']['db'],
        decode_responses=True
    )

CAPTCHA_EXPIRE = 300  # 验证码5分钟过期

def _get_font(size):
    """获取字体"""
    font_paths = [
        "arial.ttf", "msyh.ttc", "simhei.ttf", "simsun.ttc", "consola.ttf"
    ]
    for path in font_paths:
        try:
            return ImageFont.truetype(path, size)
        except:
            continue
    return ImageFont.load_default()

def generate_captcha(captcha_id):
    """生成算术验证码（个位数加减乘除）"""
    ops = ['+', '-', '*', '/']
    op = random.choice(ops)
    
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    
    if op == '-':
        if a < b:
            a, b = b, a
        result = a - b
    elif op == '/':
        result = a
        a = a * b
    elif op == '*':
        result = a * b
    else:
        result = a + b
    
    r = get_redis_client()
    r.setex(f'captcha:{captcha_id}', CAPTCHA_EXPIRE, str(result))
    
    question = f"{a} {op} {b} = ?"
    
    width, height = 180, 50
    img = Image.new('RGB', (width, height), (240, 240, 245))
    draw = ImageDraw.Draw(img)
    
    # 随机背景干扰线
    for _ in range(3):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        color = (random.randint(180, 220), random.randint(180, 220), random.randint(180, 220))
        draw.line([(x1, y1), (x2, y2)], fill=color, width=1)
    
    # 随机小圆点
    for _ in range(20):
        x, y = random.randint(0, width - 1), random.randint(0, height - 1)
        color = (random.randint(190, 230), random.randint(190, 230), random.randint(190, 230))
        draw.ellipse([(x, y), (x + 2, y + 2)], fill=color)
    
    # 文字颜色（深色随机）
    text_color = (random.randint(40, 80), random.randint(40, 80), random.randint(40, 80))
    
    font = _get_font(26)
    bbox = draw.textbbox((0, 0), question, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (width - text_w) // 2
    y = (height - text_h) // 2 - 2
    
    draw.text((x, y), question, fill=text_color, font=font)
    
    buffered = BytesIO()
    img.save(buffered, format='PNG')
    img_str = base64.b64encode(buffered.getvalue()).decode()
    
    return f"data:image/png;base64,{img_str}"

def verify_captcha(captcha_id, code):
    """Verify captcha code"""
    r = get_redis_client()
    key = f'captcha:{captcha_id}'
    stored_code = r.get(key)
    if stored_code and stored_code.lower() == code.lower():
        r.delete(key)  # 验证成功后删除
        return True
    return False
