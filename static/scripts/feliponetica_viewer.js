(() => {
	const viewer = document.querySelector('.feliponetica-viewer');
	if (!viewer) return;

	const imageContainer = viewer.querySelector('[data-viewer-image]');
	const thumbnails = viewer.querySelector('[data-viewer-thumbnails]');
	const status = viewer.querySelector('[data-viewer-status]');
	const previousButton = viewer.querySelector('[data-viewer-previous]');
	const nextButton = viewer.querySelector('[data-viewer-next]');
	const imageCount = 13;
	const baseUrl = 'https://pub-3f3b444e86564a91a7a48b63d6bdd1b5.r2.dev/images/page_content/feliponetica/';
	const images = [];
	const thumbnailButtons = [];
	let activeIndex = 0;
	let loadedCount = 0;
	let failedCount = 0;

	function updateStatus() {
		if (failedCount) {
			status.textContent = `${loadedCount} of ${imageCount} images ready. ${failedCount} could not load; check your connection and refresh.`;
		} else if (loadedCount === imageCount) {
			status.textContent = `${imageCount} images ready.`;
		} else {
			status.textContent = `${loadedCount} of ${imageCount} images ready.`;
		}
	}

	function showImage(index) {
		const image = images[index];
		if (!image || !image.complete || !image.naturalWidth) return;

		activeIndex = index;
		imageContainer.replaceChildren(image);
		thumbnailButtons.forEach((button, buttonIndex) => {
			const isActive = buttonIndex === activeIndex;
			button.classList.toggle('is-active', isActive);
			if (isActive) {
				button.setAttribute('aria-current', 'true');
				button.scrollIntoView({block: 'nearest', inline: 'nearest'});
			} else {
				button.removeAttribute('aria-current');
			}
		});
	}

	function moveImage(direction) {
		const targetIndex = (activeIndex + direction + imageCount) % imageCount;
		if (images[targetIndex] && images[targetIndex].complete && images[targetIndex].naturalWidth) {
			showImage(targetIndex);
		}
	}

	for (let index = 0; index < imageCount; index += 1) {
		const image = new Image();
		const thumbnailButton = document.createElement('button');
		const thumbnail = document.createElement('img');

		image.alt = 'Feliponetica reference';
		image.decoding = 'async';
		thumbnail.alt = '';
		thumbnail.loading = 'lazy';
		thumbnailButton.type = 'button';
		thumbnailButton.className = 'feliponetica-viewer__thumbnail';
		thumbnailButton.setAttribute('aria-label', `Show image ${index + 1}`);
		thumbnailButton.hidden = true;
		thumbnailButton.appendChild(thumbnail);
		thumbnailButton.addEventListener('click', () => showImage(index));

		image.addEventListener('load', () => {
			loadedCount += 1;
			thumbnail.src = image.src;
			thumbnailButton.hidden = false;
			if (index === activeIndex) showImage(index);
			updateStatus();
		});
		image.addEventListener('error', () => {
			failedCount += 1;
			updateStatus();
		});

		images.push(image);
		thumbnailButtons.push(thumbnailButton);
		thumbnails.appendChild(thumbnailButton);
		image.src = `${baseUrl}${index + 1}.jpg`;
	}

	previousButton.addEventListener('click', () => moveImage(-1));
	nextButton.addEventListener('click', () => moveImage(1));
	viewer.addEventListener('keydown', (event) => {
		if (event.key === 'ArrowLeft') {
			event.preventDefault();
			moveImage(-1);
		} else if (event.key === 'ArrowRight') {
			event.preventDefault();
			moveImage(1);
		}
	});

	status.textContent = 'Loading images...';
})();
