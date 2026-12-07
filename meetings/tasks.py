from celery import shared_task
from .models import Meeting


@shared_task
def generate_meeting_summary(meeting_id, recording_id=None, include_audio=True):
    """
    AI-powered meeting summarization & lightweight recording transcription task.
    Delegates to meetings.summary_service.generate_and_save_meeting_summary.
    """
    from .summary_service import generate_and_save_meeting_summary
    try:
        generate_and_save_meeting_summary(
            meeting_id=meeting_id,
            recording_id=recording_id,
            include_audio=include_audio,
        )
        return f"Summary generated for meeting {meeting_id}"
    except Meeting.DoesNotExist:
        return f"Meeting {meeting_id} not found."
    except Exception as e:
        return f"Error generating summary: {str(e)}"


@shared_task
def process_study_material_rag(material_id):
    """
    Asynchronous RAG indexing background task for Celery.
    Processes documents, video metadata, notes, and segments into vector embeddings.
    """
    from .models import StudyMaterial
    from .views.material_views import auto_chunk_and_index_rag
    try:
        material = StudyMaterial.objects.get(id=material_id)
        auto_chunk_and_index_rag(material)
        return f"Material {material_id} indexed for RAG."
    except StudyMaterial.DoesNotExist:
        return f"Material {material_id} not found."
    except Exception as e:
        return f"Error processing RAG for material {material_id}: {str(e)}"


@shared_task
def check_expired_meetings_task():
    """
    Periodic background task enforcing meeting time-limit lifecycle.
    Scans active live meetings and automatically processes expiration & presence rules.
    """
    from .models import Meeting
    from .services import check_and_process_meeting_expiration
    live_meetings = Meeting.objects.filter(status='live')
    processed_count = 0
    for meeting in live_meetings:
        processed, action = check_and_process_meeting_expiration(meeting)
        if processed:
            processed_count += 1
    return f"Processed expiration check for {processed_count} meeting(s)."


