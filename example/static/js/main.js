// Основной JavaScript файл

// Автоматическое скрытие уведомлений
$(document).ready(function() {
    setTimeout(function() {
        $('.alert').fadeOut('slow');
    }, 5000);
});

// Валидация формы заказа
function validateCheckoutForm() {
    let name = $('input[name="name"]').val();
    let email = $('input[name="email"]').val();
    let phone = $('input[name="phone"]').val();
    let address = $('textarea[name="address"]').val();

    if (!name || !email || !phone || !address) {
        alert('Пожалуйста, заполните все поля');
        return false;
    }

    let emailRegex = /^[^\s@]+@([^\s@]+\.)+[^\s@]+$/;
    if (!emailRegex.test(email)) {
        alert('Пожалуйста, введите корректный email');
        return false;
    }

    return true;
}

// Обновление предпросмотра футболки
function updateTshirtPreview(colorId, printId) {
    $.get('/get_tshirt_preview', {
        color_id: colorId,
        print_id: printId
    }, function(data) {
        if (data.tshirt_image) {
            $('#tshirtPreview').attr('src', data.tshirt_image);
        }
    });
}

// Обработка изменения количества в корзине
$('.quantity-input').on('change', function() {
    let itemId = $(this).data('item-id');
    let quantity = $(this).val();

    if (quantity < 1) {
        $(this).val(1);
        quantity = 1;
    }

    $.ajax({
        url: '/update_cart',
        method: 'POST',
        data: {
            item_id: itemId,
            quantity: quantity
        },
        success: function() {
            location.reload();
        }
    });
});

// Подтверждение удаления из корзины
$('.remove-item').on('click', function(e) {
    if (!confirm('Вы уверены, что хотите удалить этот товар из корзины?')) {
        e.preventDefault();
    }
});