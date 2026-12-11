from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django import forms
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Count

from .forms import PostForm, CommentForm
from .models import Category, Post, Comment

User = get_user_model()


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email')


def get_published_posts():
    return Post.objects.select_related(
        'author', 'location', 'category'
    ).annotate(
        comment_count=Count('comments')
    ).filter(
        is_published=True,
        category__is_published=True,
        pub_date__lte=timezone.now(),
    ).order_by('-pub_date', '-id')


def index(request):
    post_list = get_published_posts()
    paginator = Paginator(post_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/index.html',
        {'page_obj': page_obj},
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    post_list = category.posts.filter(
        is_published=True,
        category__is_published=True,
        pub_date__lte=timezone.now(),
    ).select_related(
        'author', 'location', 'category'
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date', '-id')

    paginator = Paginator(post_list, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/category.html',
        {'category': category, 'page_obj': page_obj},
    )


def post_detail(request, pk):
    post = None

    if request.user.is_authenticated:
        post = Post.objects.filter(
            pk=pk,
            author=request.user,
        ).select_related(
            'author', 'location', 'category'
        ).first()

    if post is None:
        post = get_object_or_404(
            get_published_posts(),
            pk=pk,
        )

    comments = post.comments.select_related('author')

    return render(
        request,
        'blog/detail.html',
        {
            'post': post,
            'comments': comments,
            'form': CommentForm(),
        },
    )


def profile(request, username):
    profile = get_object_or_404(User, username=username)

    if request.user == profile:
        post_list = Post.objects.filter(author=profile)
    else:
        post_list = get_published_posts().filter(author=profile)

    post_list = post_list.annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date', '-id')

    paginator = Paginator(
        post_list.select_related('author', 'location', 'category'),
        10,
    )
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'blog/profile.html',
        {
            'profile': profile,
            'page_obj': page_obj,
        },
    )


def registration(request):
    form = UserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect('blog:profile', username=user.username)

    return render(
        request,
        'registration/registration_form.html',
        {'form': form},
    )


@login_required
def edit_profile(request):
    form = ProfileEditForm(
        request.POST or None,
        instance=request.user,
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/user.html',
        {'form': form},
    )


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.user != post.author:
        return redirect('blog:post_detail', pk=post.pk)

    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post,
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', pk=post.pk)

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(get_published_posts(), pk=post_id)

    form = CommentForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()

    return redirect('blog:post_detail', pk=post.pk)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if request.user != comment.author:
        return redirect('blog:post_detail', pk=post_id)

    form = CommentForm(
        request.POST or None,
        instance=comment,
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', pk=post_id)

    return render(
        request,
        'blog/comment.html',
        {
            'form': form,
            'comment': comment,
        },
    )


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.user != post.author:
        return redirect('blog:post_detail', pk=post.pk)

    form = PostForm(instance=post)

    if request.method == 'POST':
        post.delete()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if request.user != comment.author:
        return redirect('blog:post_detail', pk=post_id)

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', pk=post_id)

    return render(
        request,
        'blog/comment.html',
        {'comment': comment},
    )
