from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ContactMessageForm, MessageForm
from .models import Conversation, Message, Notification


def contact(request):
    form = ContactMessageForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your message has been sent.')
        return redirect('contact')
    return render(request, 'contact.html', {'form': form})


@login_required
def notification_list(request):
    items = Notification.objects.filter(user=request.user)
    return render(request, 'notifications/list.html', {'notifications': items})


@login_required
def mark_read(request, pk):
    if request.method != 'POST':
        return redirect('notifications:list')
    Notification.objects.filter(pk=pk, user=request.user).update(is_read=True)
    return redirect('notifications:list')


@login_required
def mark_all_read(request):
    if request.method != 'POST':
        return redirect('notifications:list')
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect('notifications:list')


@login_required
def conversations(request):
    qs = Conversation.objects.filter(candidate=request.user) | Conversation.objects.filter(recruiter=request.user)
    return render(request, 'notifications/conversations.html', {'conversations': qs.distinct()})


@login_required
def conversation_detail(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk)
    if request.user not in {conversation.candidate, conversation.recruiter}:
        messages.error(request, 'You cannot access that conversation.')
        return redirect('notifications:conversations')
    Message.objects.filter(conversation=conversation).exclude(sender=request.user).update(is_read=True)
    form = MessageForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        message = form.save(commit=False)
        message.conversation = conversation
        message.sender = request.user
        message.save()
        recipient = conversation.candidate if request.user == conversation.recruiter else conversation.recruiter
        Notification.objects.create(user=recipient, title='New recruiter message' if request.user == conversation.recruiter else 'New candidate reply', message=message.body[:180], notification_type=Notification.Types.MESSAGE)
        messages.success(request, 'Message sent.')
        return redirect('notifications:conversation_detail', pk=pk)
    return render(request, 'notifications/conversation_detail.html', {'conversation': conversation, 'form': form})
