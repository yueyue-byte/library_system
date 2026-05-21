document.addEventListener('DOMContentLoaded', function() {
    // 借阅
    document.querySelectorAll('.borrow-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            let id = this.dataset.id;
            let title = this.dataset.title;
            if (confirm(`确认借阅《${title}》吗？`)) {
                fetch(`/reader/borrow/${id}`, { method: 'POST' })
                .then(r => r.json())
                .then(d => { alert(d.msg); if (d.success) location.reload(); });
            }
        });
    });
    // 续借
    document.querySelectorAll('.renew-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            let id = this.dataset.id;
            fetch(`/reader/renew/${id}`, { method: 'POST' })
            .then(r => r.json())
            .then(d => { alert(d.msg); if (d.success) location.reload(); });
        });
    });
    // 归还
    document.querySelectorAll('.return-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            let id = this.dataset.id;
            if (confirm('确认归还？')) {
                fetch(`/reader/return/${id}`, { method: 'POST' })
                .then(r => r.json())
                .then(d => { alert(d.msg); if (d.success) location.reload(); });
            }
        });
    });
    // 预约
    document.querySelectorAll('.reserve-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            let id = this.dataset.id;
            let title = this.dataset.title;
            if (confirm(`《${title}》当前无库存，确认预约吗？`)) {
                fetch(`/reader/borrow/${id}`, { method: 'POST' })
                .then(r => r.json())
                .then(d => { alert(d.msg); if (d.success) location.reload(); });
            }
        });
    });
});