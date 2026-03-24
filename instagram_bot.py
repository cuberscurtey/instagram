#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Instagram Unfollow Tool - نسخة البوت
"""

from instagrapi import Client
from instagrapi.exceptions import LoginRequired, TwoFactorRequired, ChallengeRequired
import os
import json
import time
import random
from typing import List, Dict
import logging
from datetime import datetime

class InstagramBot:
    """أداة Instagram مع دعم البوت"""
    
    def __init__(self, callback=None):
        self.client = None
        self.user_id = None
        self.username = None
        self.session_file = None
        self.followed_today = 0
        self.unfollowed_today = 0
        self.max_follow_per_day = 500
        self.max_unfollow_per_day = 300
        self.followed_users_file = "followed_users.txt"
        self.unfollowed_users_file = "unfollowed_users.txt"
        self.stop_action = False
        self.callback = callback
        self.is_logged_in = False
        self.waiting_for_code = False
        
        os.makedirs("sessions", exist_ok=True)
        os.makedirs("logs", exist_ok=True)
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/instagram.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def send_message(self, text: str):
        """إرسال رسالة عبر التيليجرام"""
        if self.callback:
            try:
                self.callback(text)
            except Exception as e:
                self.logger.error(f"خطأ في إرسال الرسالة: {e}")
        print(text)
    
    def load_followed_users(self) -> set:
        if os.path.exists(self.followed_users_file):
            with open(self.followed_users_file, 'r', encoding='utf-8') as f:
                return set(line.strip() for line in f if line.strip())
        return set()
    
    def save_followed_user(self, username: str):
        with open(self.followed_users_file, 'a', encoding='utf-8') as f:
            f.write(f"{username}\n")
    
    def login(self, username: str, password: str) -> bool:
        """تسجيل الدخول إلى Instagram"""
        try:
            self.username = username
            self.session_file = f"sessions/{username}.json"
            self.client = Client()
            
            self.client.set_device({
                "app_version": "316.0.0.38.109",
                "android_version": 23,
                "android_release": "6.0",
                "dpi": "420dpi",
                "resolution": "1080x1920",
                "manufacturer": "Xiaomi",
                "device": "Redmi Note 4",
                "model": "mido",
                "cpu": "qcom",
            })
            
            self.client.set_user_agent(
                "Instagram 316.0.0.38.109 Android (23/6.0; 420dpi; 1080x1920; Xiaomi; Redmi Note 4; mido; qcom; en_US)"
            )
            
            if os.path.exists(self.session_file):
                try:
                    self.client.load_settings(self.session_file)
                    self.client.login(username, password)
                    self.send_message(f"✅ تم تسجيل الدخول بنجاح (جلسة محفوظة)\n📱 المستخدم: @{username}")
                    self.is_logged_in = True
                    return self.get_user_id()
                except Exception as e:
                    self.send_message(f"⚠️ الجلسة غير صالحة: {e}")
                    try:
                        os.remove(self.session_file)
                    except:
                        pass
            
            self.send_message("⏳ جاري تسجيل الدخول...")
            self.client.login(username, password)
            self.client.dump_settings(self.session_file)
            self.send_message(f"✅ تم تسجيل الدخول بنجاح!\n📱 المستخدم: @{username}")
            self.is_logged_in = True
            return self.get_user_id()
            
        except TwoFactorRequired:
            self.waiting_for_code = True
            self.send_message("🔐 المصادقة الثنائية مطلوبة\n📱 أرسل كود التحقق (الأرقام فقط):")
            return "2fa"
            
        except ChallengeRequired:
            self.waiting_for_code = True
            self.send_message("⚠️ مطلوب تحقق أمني\n📱 أرسل الكود المرسل إلى بريدك أو هاتفك:")
            return "challenge"
            
        except Exception as e:
            self.send_message(f"❌ فشل تسجيل الدخول: {e}")
            return False
    
    def submit_code(self, code: str) -> bool:
        """إرسال كود التحقق"""
        try:
            if hasattr(self.client, 'two_factor_login'):
                self.client.two_factor_login(code)
                self.client.dump_settings(self.session_file)
                self.send_message("✅ تم التحقق بنجاح!")
                self.waiting_for_code = False
                return self.get_user_id()
            elif hasattr(self.client, 'challenge_code'):
                self.client.challenge_code(code)
                self.client.dump_settings(self.session_file)
                self.send_message("✅ تم التحقق بنجاح!")
                self.waiting_for_code = False
                return self.get_user_id()
        except Exception as e:
            self.send_message(f"❌ فشل التحقق: {e}")
            return False
        return False
    
    def get_user_id(self) -> bool:
        try:
            self.user_id = self.client.user_id
        except:
            try:
                self.user_id = self.client.user_id_from_username(self.username)
            except:
                self.send_message("❌ لا يمكن الحصول على معرف المستخدم")
                return False
        return True
    
    def get_stats(self) -> Dict:
        if not self.is_logged_in:
            return {"error": "غير مسجل الدخول"}
        
        try:
            followers = self.client.user_followers(self.user_id, amount=0)
            following = self.client.user_following(self.user_id, amount=0)
            
            non_followers = []
            for user_id, user in following.items():
                if user_id not in followers:
                    non_followers.append(user.username)
            
            return {
                "username": self.username,
                "followers": len(followers),
                "following": len(following),
                "non_followers": len(non_followers),
                "non_followers_list": non_followers[:20],
                "followed_today": self.followed_today,
                "max_follow": self.max_follow_per_day
            }
        except Exception as e:
            return {"error": str(e)}
    
    def unfollow_non_followers(self, limit: int = None) -> Dict:
        if not self.is_logged_in:
            return {"error": "غير مسجل الدخول"}
        
        try:
            self.send_message("⏳ جاري تحميل القوائم...")
            followers = self.client.user_followers(self.user_id, amount=0)
            following = self.client.user_following(self.user_id, amount=0)
            
            non_followers = []
            for user_id, user in following.items():
                if user_id not in followers:
                    non_followers.append({
                        'id': user_id,
                        'username': user.username
                    })
            
            if not non_followers:
                return {"success": True, "message": "لا يوجد حسابات لإلغاء متابعتها", "count": 0}
            
            to_unfollow = non_followers[:limit] if limit else non_followers
            
            self.send_message(f"⏳ جاري إلغاء متابعة {len(to_unfollow)} حساب...")
            
            unfollowed = 0
            failed = 0
            
            for i, user in enumerate(to_unfollow):
                if self.stop_action:
                    self.stop_action = False
                    break
                
                try:
                    self.client.user_unfollow(user['id'])
                    unfollowed += 1
                    self.unfollowed_today += 1
                    
                    if i % 10 == 0 and i > 0:
                        self.send_message(f"📊 التقدم: {i+1}/{len(to_unfollow)} - تم إلغاء متابعة {unfollowed}")
                    
                    time.sleep(random.randint(3, 5))
                    
                except Exception as e:
                    failed += 1
                    self.logger.error(f"فشل إلغاء متابعة {user['username']}: {e}")
                    time.sleep(10)
            
            result = {
                "success": True,
                "unfollowed": unfollowed,
                "failed": failed,
                "total": len(to_unfollow)
            }
            
            self.send_message(f"✅ اكتمل!\n✓ تم إلغاء متابعة: {unfollowed}\n✗ فشل: {failed}")
            return result
            
        except Exception as e:
            return {"error": str(e)}
    
    def follow_from_account(self, target: str, count: int = 50) -> Dict:
        if not self.is_logged_in:
            return {"error": "غير مسجل الدخول"}
        
        if self.followed_today >= self.max_follow_per_day:
            return {"error": f"وصلت للحد اليومي ({self.max_follow_per_day} متابعة)"}
        
        try:
            self.send_message(f"🔍 جاري البحث عن حساب @{target}...")
            target_id = self.client.user_id_from_username(target)
            
            self.send_message(f"⏳ جاري تحميل متابعي @{target}...")
            followers = self.client.user_followers(target_id, amount=min(count * 2, 200))
            
            if not followers:
                return {"error": "لا يوجد متابعين لهذا الحساب"}
            
            followed_users = self.load_followed_users()
            current_following = self.client.user_following(self.user_id, amount=0)
            current_following_ids = set(current_following.keys())
            
            available = []
            for user_id, user in followers.items():
                if (user_id != self.user_id and 
                    user_id not in current_following_ids and
                    user.username not in followed_users):
                    available.append({
                        'id': user_id,
                        'username': user.username
                    })
            
            remaining = self.max_follow_per_day - self.followed_today
            to_follow = available[:min(count, remaining)]
            
            if not to_follow:
                return {"error": "لا يوجد حسابات جديدة للمتابعة"}
            
            self.send_message(f"📊 سيتم متابعة {len(to_follow)} حساب من @{target}")
            
            followed = 0
            failed = 0
            
            for i, user in enumerate(to_follow):
                try:
                    self.client.user_follow(user['id'])
                    followed += 1
                    self.followed_today += 1
                    self.save_followed_user(user['username'])
                    
                    if i % 10 == 0 and i > 0:
                        self.send_message(f"📊 التقدم: {i+1}/{len(to_follow)} - تمت متابعة {followed}")
                    
                    time.sleep(random.randint(8, 15))
                    
                except Exception as e:
                    failed += 1
                    self.logger.error(f"فشل متابعة {user['username']}: {e}")
                    time.sleep(15)
            
            result = {
                "success": True,
                "followed": followed,
                "failed": failed,
                "total": len(to_follow)
            }
            
            self.send_message(f"✅ اكتمل!\n✓ تمت متابعة: {followed}\n✗ فشل: {failed}")
            return result
            
        except Exception as e:
            return {"error": str(e)}
    
    def mass_follow(self, count: int = 100) -> Dict:
        if not self.is_logged_in:
            return {"error": "غير مسجل الدخول"}
        
        if self.followed_today >= self.max_follow_per_day:
            return {"error": f"وصلت للحد اليومي ({self.max_follow_per_day} متابعة)"}
        
        remaining = self.max_follow_per_day - self.followed_today
        count = min(count, remaining)
        
        self.send_message(f"🔥 بدء الرشق السريع - متابعة {count} حساب")
        
        all_accounts = []
        
        try:
            suggestions = self.client.user_suggestions()
            for suggestion in suggestions[:50]:
                if suggestion.pk != self.user_id:
                    all_accounts.append({
                        'id': suggestion.pk,
                        'username': suggestion.username
                    })
            
            hashtags = ['explore', 'instagram', 'photooftheday', 'love', 'fashion']
            for hashtag in hashtags[:3]:
                medias = self.client.hashtag_medias_recent(hashtag, 30)
                for media in medias[:15]:
                    if hasattr(media, 'user'):
                        all_accounts.append({
                            'id': media.user.pk,
                            'username': media.user.username
                        })
            
        except Exception as e:
            self.logger.error(f"خطأ في جمع الحسابات: {e}")
        
        unique = {}
        followed_users = self.load_followed_users()
        current_following = self.client.user_following(self.user_id, amount=0)
        current_ids = set(current_following.keys())
        
        for acc in all_accounts:
            if (acc['id'] not in unique and 
                acc['id'] != self.user_id and 
                acc['id'] not in current_ids and
                acc['username'] not in followed_users):
                unique[acc['id']] = acc
        
        to_follow = list(unique.values())[:count]
        
        if not to_follow:
            return {"error": "لم يتم العثور على حسابات للمتابعة"}
        
        self.send_message(f"📋 تم تجهيز {len(to_follow)} حساب للرشق")
        
        followed = 0
        failed = 0
        
        for i, user in enumerate(to_follow):
            try:
                self.client.user_follow(user['id'])
                followed += 1
                self.followed_today += 1
                self.save_followed_user(user['username'])
                
                if i % 10 == 0 and i > 0:
                    self.send_message(f"📊 الرشق: {i+1}/{len(to_follow)} - تمت متابعة {followed}")
                
                time.sleep(random.randint(5, 10))
                
            except Exception as e:
                failed += 1
                if "rate" in str(e).lower() or "limit" in str(e).lower():
                    self.send_message("⚠️ تم الوصول للحد الأقصى! إيقاف الرشق...")
                    break
                time.sleep(10)
        
        result = {
            "success": True,
            "followed": followed,
            "failed": failed,
            "total": len(to_follow)
        }
        
        self.send_message(f"✅ اكتمل الرشق!\n✓ تمت متابعة: {followed}\n✗ فشل: {failed}")
        return result
    
    def logout(self):
        self.is_logged_in = False
        self.client = None
        self.send_message("✅ تم تسجيل الخروج بنجاح")