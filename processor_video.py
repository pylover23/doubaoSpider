import time 
import json
from settings import recommend_item_data_format, comment_list_data_format, user_info_format
import copy

def time_converting(timestamp: int):
    """convert timestamp to time string"""
    return time.strftime(r"%Y-%m-%d %H:%M:%S", time.localtime(timestamp))


def load_json_data(file_path: str) -> dict:
    """load json data from file"""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json_data(data: dict, file_path: str):
    """save json data to file"""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def extract_recommend_data(raw_data: dict) -> list:
    """extract data from json data"""
    recommend_list: list[dict] = []
    
    
    data = raw_data.get('data', {})
    creation_list: list[dict] = data.get('creation_list', [])
    
    for creation in creation_list:
        recommend_item_data = copy.deepcopy(recommend_item_data_format)
        
        content: dict = creation.get("content", {})
        author_info: dict= creation.get("author_info", {})
        recommend_item_data['item_id'] = creation.get("creation_id", "")
        recommend_item_data["item_text"] = content.get("extra", "").get("prompt_info").get("rewrite_prompt", "")
        recommend_item_data["used_number"] = creation.get("usage_count", 0)
        recommend_item_data["like_number"] = creation.get("community_info", {}).get("like_info", {}).get("like_count", 0)
        recommend_item_data["comment_number"] = creation.get("community_info", {}).get("comment_count", 0)
        recommend_item_data["creation_time"] = time_converting(creation.get("create_time", 1770000000))
        recommend_item_data["author_name"] = author_info.get("name", "")
        recommend_item_data["author_id"] = author_info.get("uid", "")
        
        if "video" in content.get("creativity_scene", ""):
            recommend_item_data["item_type"] = "video"
            recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.mp4"
            recommend_item_data['page_figure_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("video_info", {}).get("download_url", "")
            recommend_item_data['video_cover_img_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("cover_image_url", "")
        else:
            recommend_item_data["item_type"] = "image"
            recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.png"
            recommend_item_data['page_figure_url'] = content.get("image_content", {}).get("image_info", {}).get("raw_image", {}).get("url", "") 
            recommend_item_data['video_cover_img_url'] = ""
        
        recommend_list.append(recommend_item_data)
    
    return recommend_list


def extract_comment_data(raw_data: dict, is_reply: bool = False) -> list:
    """extract data from json data"""
    comment_list: list[dict] = []

    data = raw_data.get('data', {})
    if is_reply:
        comments: list[dict] = data.get('replies', [])
    else:
        comments: list[dict] = data.get('comments', [])

    
    for comment in comments:
        comment_data = copy.deepcopy(comment_list_data_format)
        
        comment_data['comment_id'] = comment.get("comment_id", "")
        comment_data["user_id"] = comment.get("creator_info", {}).get("user_id", "")
        comment_data["user_name"] = comment.get("creator_info", {}).get("name", "")
        comment_data["comment_time"] = time_converting(comment.get("create_time", 1770000000))
        comment_data["comment_content"] = comment.get("content", {}).get("content", "")
        comment_data["like_comment_number"] = comment.get("like_info", {}).get("like_count", 0)
        comment_data["reply_number"] = comment.get("reply_count", 0)
        comment_data["subcomment"] = comment.get("reply_list", [])
        
        if is_reply:
            comment_data["parent_id"] = comment.get("parent_id", "")
        
        comment_list.append(comment_data)

    
    return comment_list


def extract_user_data(raw_data: dict) -> list:
    """extract data from json data"""

    user_creation_list: list[dict] = []

    data = raw_data.get('data', {})
    raw_creation_list: list[dict] = data.get('creation_list', [])
    for creation in raw_creation_list:
        user_info = copy.deepcopy(user_info_format)
        user_info['user_id'] = creation.get("author_info", {}).get("uid", "")
        user_info['user_name'] = creation.get("author_info", {}).get("name", "")
        user_info['history_items_ids'].append(creation.get("creation_id", ""))
        user_creation_list.append(user_info)
        
    return user_creation_list


def extract_item_type_url(raw_data: dict) -> dict:
    data = raw_data.get('data', {})
    creation_list: list[dict] = data.get('creation_list', [])

    creation = creation_list[0]
    content: dict = creation.get("content", {})

    recommend_item_data = dict()

    if "video" in content.get("creativity_scene", ""):
        recommend_item_data["item_type"] = "video"
        recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.mp4"
        if not content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("video_info", {}).get("download_url", ""):
            recommend_item_data['page_figure_url'] = content.get("video_user_content", {}).get("video_info", {}).get("download_url", "")
            recommend_item_data['video_cover_img_url'] = content.get("video_user_content", {}).get("cover_image", {}).get("preview_img", {}).get("url", "")
        else:
            recommend_item_data['page_figure_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("video_info", {}).get("download_url", "")
            recommend_item_data['video_cover_img_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("cover_image_url", "")
    else:
        recommend_item_data["item_type"] = "image"
        recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.png"
        recommend_item_data['page_figure_url'] = content.get("image_content", {}).get("image_info", {}).get("raw_image", {}).get("url", "")
        recommend_item_data['video_cover_img_url'] = ""

    return recommend_item_data


def extract_one_work(raw_data: dict) -> dict:
    """extract data from json data"""
    data = raw_data.get('data', {})
    creation_list: list[dict] = data.get('creation_list', [])
    
    creation = creation_list[0]
    
    recommend_item_data = copy.deepcopy(recommend_item_data_format)

    
    content: dict = creation.get("content", {})
    author_info: dict= creation.get("author_info", {})
    recommend_item_data['item_id'] = creation.get("creation_id", "")
    recommend_item_data["item_text"] = content.get("extra", "").get("prompt_info").get("rewrite_prompt", "")
    recommend_item_data["used_number"] = creation.get("usage_count", 0)
    recommend_item_data["like_number"] = creation.get("community_info", {}).get("like_info", {}).get("like_count", 0)
    recommend_item_data["comment_number"] = creation.get("community_info", {}).get("comment_count", 0)
    recommend_item_data["creation_time"] = time_converting(creation.get("create_time", 1770000000))
    recommend_item_data["author_name"] = author_info.get("name", "")
    recommend_item_data["author_id"] = author_info.get("uid", "")
    
    if "video" in content.get("creativity_scene", ""):
        recommend_item_data["item_type"] = "video"
        recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.mp4"
        if not content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("video_info", {}).get("download_url", ""):
            recommend_item_data['page_figure_url'] = content.get("video_user_content", {}).get("video_info", {}).get("download_url", "")
            recommend_item_data['video_cover_img_url'] = content.get("video_user_content", {}).get("cover_image", {}).get("preview_img", "").get("url", "")
        else:
            recommend_item_data['page_figure_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("video_info", {}).get("download_url", "")
            recommend_item_data['video_cover_img_url'] = content.get("video_user_content", {}).get("unwatermarked_video_info", {}).get("cover_image_url", "")
    else:
        recommend_item_data["item_type"] = "image"
        recommend_item_data['page_figure'] = f"{creation.get('creation_id', '0')}.png"
        recommend_item_data['page_figure_url'] = content.get("image_content", {}).get("image_info", {}).get("raw_image", {}).get("url", "") 
        recommend_item_data['video_cover_img_url'] = ""

    return recommend_item_data

