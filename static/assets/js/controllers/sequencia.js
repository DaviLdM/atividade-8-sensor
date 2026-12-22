angular.module('deciframeApp').controller('SequenciaController', function($http, $window, ngProgressFactory, $anchorScroll, $location, GENEROS) {
  var vm = this;
  vm.sequenciasFamosas = [];
  vm.acordesSugeridos = [];
  vm.novaSequencia = {'nome': '', 'acordes': ''};
  vm.erroCadastro = '';
  vm.mensagemCadastro = '';
  vm.minhaSequencia = {};
  vm.isSearching = false;
  vm.showSearchResultsCount = false;
  vm.esfigeSpeech =  "";
  vm.musics = [];
  vm.generos = GENEROS;
  vm.meuGenero = "";
  vm.progressbar = ngProgressFactory.createInstance();

  var criarSequencia = function(registro) {
    var acordes = [];
    for (var i = 0; i < registro.acordes.length; i++) {
      acordes.push({'acorde': registro.acordes[i], 'cor': '#2E1C74'});
    }
    return {'id': registro.id, 'nome': registro.nome, 'acordes': acordes};
  };

  var carregarCatalogo = function(depois) {
    $http.get('sequencias')
      .success(function(data) {
        vm.sequenciasFamosas = [];
        for (var i = 0; i < data.length; i++) {
          vm.sequenciasFamosas.push(criarSequencia(data[i]));
        }
        if (depois) {
          depois();
        }
      })
      .error(function() {
        vm.erroCadastro = 'Não foi possível carregar as sequências.';
      });
  };

  $http.get('acordes')
    .success(function(data) {
      vm.acordesSugeridos = data;
    });

  carregarCatalogo();

  vm.temAcorde = function(acorde) {
    if (vm.minhaSequencia.acordes) {
      return (vm.minhaSequencia.acordes.indexOf(acorde) > -1);
    } else {
      return false;
    }
  }

  var createChordsString = function(chords) {
    var str = "";
    for (var i = 0; i < chords.length; i++) {
      str = str.concat(chords[i].acorde, ',');
    }
    return str.substring(0, str.length-1);
  }

  vm.cadastrarSequencia = function() {
    var acordes = [];
    var partes = vm.novaSequencia.acordes.split(',');
    for (var i = 0; i < partes.length; i++) {
      var acorde = partes[i].trim();
      if (acorde) {
        acordes.push(acorde);
      }
    }
    vm.erroCadastro = '';
    vm.mensagemCadastro = '';

    $http.post('sequencias', {'nome': vm.novaSequencia.nome, 'acordes': acordes})
      .success(function(data) {
        vm.mensagemCadastro = 'Sequência cadastrada.';
        vm.novaSequencia = {'nome': '', 'acordes': ''};
        carregarCatalogo(function() {
          vm.pesquisarPorSequencia(criarSequencia(data));
        });
      })
      .error(function(data) {
        vm.erroCadastro = (data && data.erro) ? data.erro : 'Não foi possível cadastrar.';
        if (data && data.id) {
          carregarCatalogo(function() {
            for (var i = 0; i < vm.sequenciasFamosas.length; i++) {
              if (vm.sequenciasFamosas[i].id === data.id) {
                vm.pesquisarPorSequencia(vm.sequenciasFamosas[i]);
                break;
              }
            }
          });
        }
      });
  }

  vm.pesquisarPorSequencia = function(sequencia) {
    if (sequencia) {
      vm.minhaSequencia = sequencia;
    }
    vm.progressbar.start();
    vm.esfigeSpeech = "Procurando músicas com base na sequencia...";
    vm.isSearching = true;
    vm.musics = [];

    var apiUrl = "";
    var searchString = "similares?sequencia=".concat(createChordsString(vm.minhaSequencia.acordes));
    if (vm.meuGenero !== "" && vm.meuGenero !== null) {
      searchString += "&generos="+vm.meuGenero;
    }
    $http.get(apiUrl.concat(searchString))
      .success(function(data) {
        vm.progressbar.complete();
        vm.esfigeSpeech = "Encontrei essas músicas";
        vm.isSearching = false;
        vm.showSearchResultsCount = true;
        vm.musics = data;
      })
      .error(function(data) {
        vm.esfigeSpeech = "Ops! Algo errado.";
        vm.isSearching = false;
        vm.showSearchResultsCount = false;
      });
  }

  vm.limparPesquisa = function() {
    vm.minhaSequencia = {};
    vm.musics = [];
  }

  vm.goToLirics = function(music) {
    $window.open(music.url);
  };

  vm.goToResults = function() {
    vm.showSearchResultsCount = false;
    $("body").animate({scrollTop: $("#results").offset().top}, "slow");
  };
});
