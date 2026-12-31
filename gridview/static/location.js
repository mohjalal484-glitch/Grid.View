function requestGridViewLocation(button, success, failure) {
  if (!navigator.geolocation) {
    failure('Location is unavailable in this browser.');
    return;
  }
  button.disabled = true;
  navigator.geolocation.getCurrentPosition(
    success,
    error => {
      const message = error.code === 1
        ? 'Location permission was blocked. Allow it in your browser site settings and try again.'
        : 'Could not get your location. Check GPS/location services and try again.';
      failure(message);
    },
    { enableHighAccuracy: false, timeout: 12000, maximumAge: 300000 }
  );
}

document.querySelectorAll('[data-gps-submit]').forEach(button => {
  button.addEventListener('click', () => {
    const form = button.closest('form');
    const status = document.getElementById('gear-gps-status');
    requestGridViewLocation(button, position => {
      form.elements.lat.value = position.coords.latitude;
      form.elements.lon.value = position.coords.longitude;
      form.requestSubmit();
    }, message => {
      if (status) status.textContent = message;
      button.disabled = false;
    });
  });
});

document.querySelectorAll('[data-gps-listing]').forEach(button => {
  button.addEventListener('click', () => {
    const form = button.closest('form');
    const status = document.getElementById('listing-gps-status');
    requestGridViewLocation(button, position => {
      form.elements.latitude.value = position.coords.latitude;
      form.elements.longitude.value = position.coords.longitude;
      status.textContent = 'Private GPS pin added. Your pickup area remains the public location.';
      button.disabled = false;
    }, message => {
      if (status) status.textContent = message;
      button.disabled = false;
    });
  });
});

document.querySelectorAll('[data-gps-clear]').forEach(button => {
  button.addEventListener('click', () => {
    const form = button.closest('form');
    form.elements.latitude.value = '';
    form.elements.longitude.value = '';
    const status = document.getElementById('listing-gps-status');
    if (status) status.textContent = 'GPS pin removed. Your public pickup area is unchanged.';
  });
});
